"""Authenticated DWC frontend RPC. No raw console traffic belongs on this port."""

import os
from hmac import compare_digest

from fastapi import APIRouter, HTTPException
from fastapi import Request as HttpRequest
from fastapi import Response as HttpResponse
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backends.library.database.engine import get_engine
from backends.protocols.dwc import (
    dls1,
    gamestats2,
    gamesync,
    gts,
    mkw,
    nas,
    plaza,
    terminal,
    vldt,
    wapp,
    wc24,
)
from core.contracts.dwc.http import Request, Response
from core.contracts.dwc.services import GENERATIONS, ServiceName, body_limit, rpc_token

router = APIRouter(prefix="/internal/dwc", tags=["Nintendo DWC"])

_HANDLERS = {
    ServiceName.NAS: nas.handle,
    ServiceName.DLS1: dls1.handle,
    ServiceName.STATS: gamestats2.handle,
    ServiceName.WC24: wc24.handle,
    ServiceName.WAPP: wapp.handle,
    ServiceName.MKW: mkw.handle,
    ServiceName.GTS: gts.handle,
    ServiceName.GAMESYNC: gamesync.handle,
    ServiceName.PLAZA: plaza.handle,
    ServiceName.VLDT: vldt.handle,
    ServiceName.GEN4: terminal.handle,
    ServiceName.GEN5: terminal.handle,
}


def check_storage() -> None:
    """Fail at startup if the operator enabled DWC on an old database."""
    if not os.getenv("UNISPY_DWC_RPC_TOKEN"):
        return
    rpc_token()
    with get_engine().connect() as conn:
        installed = conn.scalar(
            text(
                "SELECT to_regclass('dwc.nas_accounts') IS NOT NULL "
                "AND to_regclass('dwc.pkmn_terminal_gallery') IS NOT NULL"
            )
        )
        if not installed:
            raise RuntimeError("Apply common/migrations/dwc.sql before enabling DWC")


def _target(service: ServiceName, path: str) -> ServiceName:
    # The two Pokémon titles use the same hostname as generic rankings.
    # Route locally to the same handlers used by the dedicated listeners.
    if service == ServiceName.STATS:
        if path.startswith("/pokemondpds/web/enc/lobby/"):
            return ServiceName.PLAZA
        if path.split("/", 2)[1].lower() in {"pokemondpds", "syachi2ds"}:
            return ServiceName.GTS
    return service


def dispatch(service: ServiceName, request: Request) -> Response:
    if service in GENERATIONS:
        if (
            request.method != "TCP"
            or request.path != GENERATIONS[service]
            or not 320 <= len(request.body) <= 7820
            or int.from_bytes(request.body[:4], "little") != len(request.body)
        ):
            return Response(status=400)
    elif request.method == "TCP":
        return Response(status=405)
    if len(request.body) > body_limit(service, request.path):
        return Response(status=413)
    service = _target(service, request.path)
    if (
        request.path == "/"
        and request.method in {"GET", "HEAD"}
        and service
        in {
            ServiceName.GTS,
            ServiceName.VLDT,
            ServiceName.PLAZA,
            ServiceName.GAMESYNC,
        }
    ):
        return Response(
            body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
        )

    try:
        with Session(get_engine()) as db, db.begin():
            return _HANDLERS[service](db, request)
    except SQLAlchemyError as exc:
        raise HTTPException(503, "DWC storage unavailable") from exc


def _process(service: ServiceName, data: bytearray) -> HttpResponse:
    try:
        message = Request.model_validate_json(data)
    except ValidationError as exc:
        raise HTTPException(400, "Invalid DWC message") from exc
    response = dispatch(service, message)
    return HttpResponse(response.model_dump_json(), media_type="application/json")


@router.post("/{service}")
async def exchange(service: ServiceName, request: HttpRequest) -> HttpResponse:
    try:
        token = rpc_token()
    except ValueError as exc:
        raise HTTPException(404, "DWC not enabled") from exc
    credentials = request.headers.getlist("authorization")
    if len(credentials) != 1 or not compare_digest(
        credentials[0].encode(), ("Bearer " + token).encode()
    ):
        raise HTTPException(403, "Untrusted DWC frontend")
    # Bound the Base64 RPC envelope before parsing. The decoded path-specific
    # limit is checked again in dispatch, including for internal publication.
    limit = (body_limit(service, "/internal/") + 2) // 3 * 4 + 256 * 1024
    data = bytearray()
    async for part in request.stream():
        if len(data) + len(part) > limit:
            raise HTTPException(413, "DWC message too large")
        data.extend(part)
    return await run_in_threadpool(_process, service, data)
