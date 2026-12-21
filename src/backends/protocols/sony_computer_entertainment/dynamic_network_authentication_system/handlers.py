"""Regional DNAS endpoints for registered titles and operator catalogs."""

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.sony_computer_entertainment.dynamic_network_authentication_system_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gateway import GatewayPayload
from core.contracts.sony_computer_entertainment import (
    dynamic_network_authentication_system as dnas,
)

from . import admin
from . import data as storage
from .requests import DNASRequest
from .responses import DNASResponse


def _select(
    db: Session, request: fnt.DNASRequest, region: str, endpoint: str
) -> dnas.DNASResult | None:
    if request.lookup == "missing":
        return None
    if endpoint == "connect" and request.lookup == "issue":
        row = storage.select_dnas_titles(db, {"id": request.title_id}).first()
        if row and request.can_generate:
            if not request.fingerprint or not request.challenge:
                raise ValueError("Invalid handshake")
            sealed = bytes(row.sealed_key or b"")
            if not request.token_hash:
                return dnas.DNASResult(
                    layout="connect", sealed_key=sealed, token_prefix=row.token_prefix
                )
            if (
                len(request.token_hash) != 32
                or request.token_prefix != row.token_prefix
                or request.sealed_key != sealed
            ):
                raise ValueError("Title changed during handshake")
            storage.delete_dnas_sessions(db)
            storage.insert_dnas_sessions(
                db,
                {
                    "hash": request.token_hash,
                    "region": region,
                    "ip": request.client_ip,
                    "title": row.title_id,
                    "echo": request.challenge,
                },
            )
            return dnas.DNASResult(layout="connect")
    if endpoint == "others" and request.lookup == "resume" and request.token_hash:
        echo = storage.select_dnas_sessions(
            db,
            {
                "value": request.token_hash,
                "region": region,
                "ip": request.client_ip,
            },
        )
        if echo is not None:
            return dnas.DNASResult(layout="follow", body=bytes(echo))
    template = storage.select_dnas_responses(
        db,
        {
            "region": region,
            "endpoint": endpoint,
            "title": request.title,
            "kind": request.kind,
        },
    )
    if template is None:
        return None
    return dnas.DNASResult(
        layout="template" if endpoint == "connect" else "plain", body=bytes(template)
    )


def _route(db: Session, request: fnt.DNASRequest) -> GatewayPayload:
    if len(request.body) > 65536:
        return GatewayPayload(status=413)
    if request.path == admin.PATH or request.path.startswith(admin.PATH + "/"):
        return admin.handle(db, request)
    if not request.region or not request.endpoint:
        return GatewayPayload(status=400)
    result = _select(db, request, request.region, request.endpoint)
    if result is None:
        fallback = storage.select_dnas_error_response(db)
        if fallback is None:
            return GatewayPayload(status=503)
        result = dnas.DNASResult(body=bytes(fallback))

    return result


class DNASHandler(HandlerBase[DNASRequest]):
    _request: DNASRequest
    _result: dnas.DNASResult
    response: DNASResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = dnas.DNASResult.model_validate(
            self._process(self._session, self._request.data), from_attributes=True
        )

    def _process(self, db: Session, request: fnt.DNASRequest) -> GatewayPayload:
        try:
            with db.begin_nested():
                return _route(db, request)
        except (
            ValueError,
            TypeError,
            RecursionError,
            OSError,
            SQLAlchemyError,
        ):
            # The response must never contain raw key material or parser/driver diagnostics.
            return GatewayPayload(status=503)
