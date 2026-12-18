"""Protocol-independent registration, renewal, shutdown and discovery."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import backends.services.requests as req
from backends.library.database.engine import get_engine
from backends.library.utils.misc import check_public_ip
from backends.services.frontend_auth import lease_instance
from backends.services.register import (
    LeaseConflict,
    heartbeat_services,
    list_services,
    register_services,
    unregister,
)
from core.configs import ServerConfig

router = APIRouter(tags=["Services"])


def _client_ip(request: Request, config: ServerConfig) -> str:
    if request.client is None:
        raise HTTPException(400, "Missing frontend address")
    check_public_ip(request.client.host, config.listening_address)
    return request.client.host


@router.post("/services")
@router.post("/services/{protocol}/{name}")
def services(body: req.DiscoveryRequest, request: Request) -> list[dict]:
    data = body.data
    protocol = request.path_params.get("protocol", data.protocol)
    name = request.path_params.get("name", data.name)
    online, server_id, server_name = data.online, data.server_id, data.server_name
    if protocol != (data.protocol or protocol) or name != (data.name or name):
        raise HTTPException(400, "Conflicting discovery filters")
    if name is not None and server_name is not None and name != server_name:
        raise HTTPException(400, "Conflicting service names")
    try:
        with Session(get_engine()) as session:
            return list_services(
                protocol,
                name if name is not None else server_name,
                online,
                server_id,
                db=session,
            )
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Registry unavailable") from exc


def _activate(
    request: Request, config: ServerConfig, instance: UUID | None, *, renew: bool
) -> dict:
    external_ip = _client_ip(request, config)
    fn = heartbeat_services if renew else register_services
    try:
        with Session(get_engine()) as session, session.begin():
            return fn(
                config,
                external_ip,
                lease_instance(request, instance) or config.server_id,
                session,
            )
    except LeaseConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Registry unavailable") from exc


@router.post("/")
@router.post("/services/register")
def register(request: Request, body: req.RegistrationRequest) -> dict:
    return _activate(request, body.data.config, body.data.instance, renew=False)


@router.post("/services/heartbeat")
def heartbeat(request: Request, body: req.RegistrationRequest) -> dict:
    return _activate(request, body.data.config, body.data.instance, renew=True)


@router.post("/services/unregister")
def remove_service(request: Request, body: req.RemovalRequest) -> dict[str, bool]:
    config, instance = body.data.config, body.data.instance
    _client_ip(request, config)
    try:
        with Session(get_engine()) as session, session.begin():
            return {
                "removed": unregister(
                    config.server_id,
                    config.server_name,
                    lease_instance(request, instance) or instance,
                    config.protocol,
                    db=session,
                )
            }
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Registry unavailable") from exc
