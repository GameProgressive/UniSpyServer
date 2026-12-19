"""Regional DNAS endpoints for registered titles and operator catalogs."""

import re
from hashlib import sha256

from cryptography.exceptions import InvalidTag, UnsupportedAlgorithm
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.sony_computer_entertainment.dynamic_network_authentication_system_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gateway import GatewayPayload
from core.contracts.sony_computer_entertainment import (
    dynamic_network_authentication_system as dnas,
)
from core.settings import runtime_options

from . import admin, keys
from . import data as storage
from .requests import DNASRequest
from .responses import DNASResponse


def _text(status: int, message: str) -> GatewayPayload:
    return GatewayPayload(
        status=status,
        body=message.encode(),
        headers={"content-type": "text/plain; charset=utf-8"},
    )


def _select(
    db: Session, request: fnt.DNASRequest, region: str, endpoint: str
) -> dnas.DNASResult | None:
    if len(request.kind) != 4 or len(request.title) != 8:
        return None
    if endpoint == "connect" and request.kind in dnas.CONNECT:
        row = storage.select_dnas_titles(db, {"id": request.title.hex()}).first()
        if row and runtime_options.get("UNISPY_SCE_DNAS_MASTER_SEED_FILE"):
            if (
                not request.can_generate
                or not request.fingerprint
                or len(request.challenge) != 32
            ):
                raise ValueError("Invalid handshake")
            key = keys.resolve(
                row.title_id, bytes(row.sealed_key) if row.sealed_key else None
            )
            token = (row.token_prefix + request.fingerprint).encode("ascii")
            signature = keys.issue_signature(key, token)
            storage.delete_dnas_sessions(db)
            storage.insert_dnas_sessions(
                db,
                {
                    "hash": sha256(token).digest(),
                    "region": region,
                    "ip": request.client_ip,
                    "title": row.title_id,
                    "echo": request.challenge,
                },
            )
            return dnas.DNASResult(layout="connect", body=signature, token=token)
    if (
        endpoint == "others"
        and request.kind in dnas.OTHERS
        and (request.challenge or request.token_hash)
    ):
        match = "challenge" if request.challenge else "token_hash"
        echo = storage.select_dnas_sessions(
            db,
            match,
            {
                "value": request.challenge or request.token_hash,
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
        return _text(413, "payload too large")
    if request.path == admin.PATH or request.path.startswith(admin.PATH + "/"):
        return admin.handle(db, request)
    if request.method != "POST":
        return _text(405, "method not allowed")
    match = re.fullmatch(r"/(us|gai|eu)-gw/v2\.5_(i-connect|others)", request.path)
    if not match:
        return _text(404, "not found")
    region, endpoint = match.groups()
    if request.body:
        return _text(400, "Unexpected payload")
    result = _select(db, request, region, endpoint.removeprefix("i-"))
    if result is None:
        fallback = storage.select_dnas_error_response(db)
        if fallback is None:
            return _text(503, "service unavailable")
        result = dnas.DNASResult(body=bytes(fallback))
    result.headers = {"content-type": "image/gif"}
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
            InvalidTag,
            UnsupportedAlgorithm,
            SQLAlchemyError,
        ):
            # The response must never contain raw key material or parser/driver diagnostics.
            return _text(503, "service unavailable")
