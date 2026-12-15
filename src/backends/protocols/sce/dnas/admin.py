"""Authenticated administration of local DNAS titles."""

import hmac
import json
import os
import re

from cryptography.exceptions import UnsupportedAlgorithm
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Request, Response

from . import keys

PATH = "/dnas/titles"
_FIELDS = """title_id,name,key_ref,token_prefix,enabled,
    floor(extract(epoch FROM created_at))::bigint AS created_at"""


def _json(status: int, data: object = None) -> Response:
    return Response(
        status=status,
        headers={"content-type": "application/json"},
        body=json.dumps(data).encode() if data is not None else b"",
    )


def _register(db: Session, raw: bytes) -> Response:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise TypeError
    title = data.get("title_id")
    name = data.get("name")
    prefix = data.get(
        "token_prefix", os.getenv("UNISPY_SCE_DNAS_SIG_TOKEN_PREFIX", "U")
    )
    mode = data.get("key_ref", "derived")
    pem = data.get("private_pem")
    if (
        not isinstance(title, str)
        or not re.fullmatch("[0-9a-f]{16}", title)
        or not isinstance(name, str)
        or not 1 <= len(name.encode()) <= 128
        or not name.isprintable()
        or not isinstance(prefix, str)
        or not re.fullmatch(r"[!-~]", prefix)
        or mode not in ("derived", "explicit")
        or (mode == "explicit" and not isinstance(pem, str))
        or (mode == "derived" and pem is not None)
    ):
        raise ValueError
    sealed = keys.seal(title, pem.encode()) if isinstance(pem, str) else None
    inserted = (
        db.execute(
            text(f"""
        INSERT INTO sce.dnas_titles(title_id,name,key_ref,token_prefix,sealed_key)
        VALUES (:id,:name,:ref,:prefix,:sealed)
        ON CONFLICT (title_id) DO UPDATE SET
            name=excluded.name,key_ref=excluded.key_ref,token_prefix=excluded.token_prefix,
            sealed_key=excluded.sealed_key,enabled=true,created_at=now()
        RETURNING {_FIELDS}
    """),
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
    db.execute(text("DELETE FROM sce.dnas_sessions WHERE title_id=:id"), {"id": title})
    return _json(200, dict(inserted))


def handle(db: Session, request: Request) -> Response:
    secret = os.getenv("UNISPY_SCE_DNAS_ADMIN_TOKEN", "")
    provided = request.headers.get("authorization", "")
    if not secret or not hmac.compare_digest(
        provided.encode(), b"Bearer " + secret.encode()
    ):
        return Response(
            status=403,
            headers={"content-type": "text/plain; charset=utf-8"},
            body=b"admin authorization required",
        )
    if request.method == "GET" and request.path == PATH:
        rows = db.execute(
            text(f"SELECT {_FIELDS} FROM sce.dnas_titles ORDER BY title_id")
        ).mappings()
        return _json(200, [dict(row) for row in rows])
    if request.method == "POST" and request.path == PATH:
        try:
            return _register(db, request.body)
        except (ValueError, TypeError, RecursionError, UnsupportedAlgorithm):
            return _json(400, {"error": "invalid title or key configuration"})
    if request.method == "DELETE":
        title = request.path.removeprefix(PATH + "/")
        if not re.fullmatch("[0-9a-f]{16}", title):
            return _json(400, {"error": "invalid title id"})
        deleted = db.scalar(
            text(
                "DELETE FROM sce.dnas_titles WHERE title_id=:title RETURNING title_id"
            ),
            {"title": title},
        )
        return _json(204) if deleted else _json(404, {"error": "unknown title"})
    return _json(404, {"error": "not found"})
