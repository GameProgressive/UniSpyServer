"""Authenticated administration of local DNAS titles."""

import hmac
import json
import re

from core.contracts.sony_computer_entertainment.dynamic_network_authentication_system_requests import (
    DNASRequest,
)
from sqlalchemy.orm import Session

from core.contracts.gateway import GatewayPayload
from core.settings import runtime_options

from . import data as storage

PATH = "/dnas/titles"


def _json(status: int, data: object = None) -> GatewayPayload:
    return GatewayPayload(
        status=status,
        headers={"content-type": "application/json"},
        body=json.dumps(data).encode() if data is not None else b"",
    )


def _register(db: Session, raw: bytes, sealed: bytes | None) -> GatewayPayload:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise TypeError
    title = data.get("title_id")
    name = data.get("name")
    prefix = data.get(
        "token_prefix", runtime_options.get("UNISPY_SCE_DNAS_SIG_TOKEN_PREFIX", "U")
    )
    mode = data.get("key_ref", "derived")

    if (
        not isinstance(title, str)
        or not re.fullmatch("[0-9a-f]{16}", title)
        or not isinstance(name, str)
        or not 1 <= len(name.encode()) <= 128
        or not name.isprintable()
        or not isinstance(prefix, str)
        or not re.fullmatch(r"[!-~]", prefix)
        or mode not in ("derived", "explicit")
        or "private_pem" in data
        or (mode == "explicit") != bool(sealed)
    ):
        raise ValueError
    inserted = (
        storage.insert_dnas_titles(
            db,
            {
                "id": title,
                "name": name,
                "ref": title if sealed else "derived",
                "prefix": prefix,
                "sealed": sealed,
            },
        )
        .mappings()
        .one()
    )
    storage.delete_dnas_sessions_register(db, {"id": title})
    return _json(200, dict(inserted))


def handle(db: Session, request: DNASRequest) -> GatewayPayload:
    secret = runtime_options.get("UNISPY_SCE_DNAS_ADMIN_TOKEN", "")
    provided = request.headers.get("authorization", "")
    if not secret or not hmac.compare_digest(
        provided.encode(), b"Bearer " + secret.encode()
    ):
        return GatewayPayload(
            status=403,
            headers={"content-type": "text/plain; charset=utf-8"},
            body=b"admin authorization required",
        )
    if request.method == "GET" and request.path == PATH:
        rows = storage.select_dnas_titles_handle(db).mappings()
        return _json(200, [dict(row) for row in rows])
    if request.method == "POST" and request.path == PATH:
        try:
            return _register(db, request.body, request.sealed_key or None)
        except (ValueError, TypeError, RecursionError):
            return _json(400, {"error": "invalid title or key configuration"})
    if request.method == "DELETE":
        title = request.path.removeprefix(PATH + "/")
        if not re.fullmatch("[0-9a-f]{16}", title):
            return _json(400, {"error": "invalid title id"})
        deleted = storage.delete_dnas_titles(db, {"title": title})
        return _json(204) if deleted else _json(404, {"error": "unknown title"})
    return _json(404, {"error": "not found"})
