"""Protocol-independent registration, renewal, shutdown and discovery."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from backends.library.utils.misc import check_public_ip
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


@router.get("/services")
@router.get("/services/{protocol}/{name}")
def services(
    protocol: str | None = None,
    name: str | None = None,
    online: bool | None = None,
    server_id: UUID | None = None,
    server_name: str | None = None,
) -> list[dict]:
    """Return all matching registrations, including offline nodes unless filtered."""
    if name is not None and server_name is not None and name != server_name:
        raise HTTPException(400, "Conflicting service names")
    try:
        return list_services(
            protocol, name if name is not None else server_name, online, server_id
        )
    except (RedisError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Registry unavailable") from exc


def _activate(
    request: Request, config: ServerConfig, instance: UUID | None, *, renew: bool
) -> dict:
    external_ip = _client_ip(request, config)
    fn = heartbeat_services if renew else register_services
    try:
        return fn(config, external_ip, instance or config.server_id)
    except LeaseConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except (RedisError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Registry unavailable") from exc


@router.post("/")
@router.post("/services/register")
def register(
    request: Request, config: ServerConfig, instance: UUID | None = None
) -> dict:
    return _activate(request, config, instance, renew=False)


@router.post("/services/heartbeat")
def heartbeat(
    request: Request, config: ServerConfig, instance: UUID | None = None
) -> dict:
    return _activate(request, config, instance, renew=True)


@router.post("/services/unregister")
def remove_service(
    request: Request, config: ServerConfig, instance: UUID
) -> dict[str, bool]:
    _client_ip(request, config)
    try:
        return {
            "removed": unregister(
                config.server_id, config.server_name, instance, config.protocol
            )
        }
    except (RedisError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Registry unavailable") from exc
