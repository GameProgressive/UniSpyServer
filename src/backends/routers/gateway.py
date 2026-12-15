"""Validated, authenticated RPC to fixed protocol modules, never user-named imports."""

from collections.abc import Callable
from functools import cache
from hmac import compare_digest
from importlib import import_module

from fastapi import APIRouter, HTTPException
from fastapi import Request as HttpRequest
from fastapi import Response as HttpResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backends.library.database.engine import get_engine
from core.contracts.gateway import Request, Response
from core.contracts.listeners import ENDPOINTS, Endpoint, rpc_token
from core.contracts.routes import ROUTES

router = APIRouter(prefix="/internal/protocols", tags=["Protocol listeners"])


@cache
def handler_for(name: str) -> Callable[[Session, Request], Response]:
    spec = ENDPOINTS[name]
    return import_module(f"backends.protocols.{spec.family}.{spec.module}").handle


def _validate(spec: Endpoint, packet: Request) -> None:
    if len(packet.body) > spec.limit:
        raise HTTPException(413, "Request too large")
    if spec.transport == "http":
        if packet.method not in {
            "GET",
            "HEAD",
            "OPTIONS",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
        }:
            raise HTTPException(400, "Expected HTTP")
        return
    if packet.path != spec.path or not packet.client_port or not packet.server_port:
        raise HTTPException(400, "Invalid socket metadata")
    if spec.transport == "udp":
        if packet.method != "UDP":
            raise HTTPException(400, "Expected datagram")
    elif (
        packet.method not in {"OPEN", "CLOSE", "TCP", "TICK"}
        or not packet.connection_id
    ):
        raise HTTPException(400, "Invalid TCP connection")


def _dispatch(name: str, data: bytearray) -> HttpResponse:
    try:
        packet = Request.model_validate_json(data)
    except ValidationError as exc:
        raise HTTPException(400, "Invalid protocol envelope") from exc
    _validate(ENDPOINTS[name], packet)
    handle = handler_for(name)
    try:
        with Session(get_engine()) as db, db.begin():
            result = handle(db, packet)
            content = result.model_dump_json()
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Protocol storage unavailable") from exc
    return HttpResponse(content, media_type="application/json")


@router.post("/{name}")
async def gateway(name: str, request: HttpRequest) -> HttpResponse:
    spec = ENDPOINTS.get(name)
    if not spec or name in ROUTES:
        raise HTTPException(404, "Unknown listener")
    try:
        token = rpc_token()
    except ValueError as exc:
        raise HTTPException(404, "Gateway disabled") from exc
    auth = request.headers.getlist("authorization")
    if len(auth) != 1 or not compare_digest(
        auth[0].encode(), ("Bearer " + token).encode()
    ):
        raise HTTPException(403, "Untrusted listener")
    cap = (spec.limit + 2) // 3 * 4 + 256 * 1024
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > cap:
            raise HTTPException(413, "Message too large")
        data.extend(chunk)
    return await run_in_threadpool(_dispatch, name, data)
