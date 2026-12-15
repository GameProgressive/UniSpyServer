"""Arcade response and legacy profile authentication helpers."""

import hashlib
import re
from hmac import compare_digest
from urllib.parse import parse_qsl

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Response

TEXT = "text/plain; charset=Windows-1252"
Params = dict[str, str]


def query(raw: str) -> Params:
    pairs = parse_qsl(raw, keep_blank_values=True, max_num_fields=128, errors="strict")
    values: Params = {}
    for key, value in pairs:
        if "\0" in key or "\0" in value:
            raise ValueError("Invalid query")
        values.setdefault(key.lower(), value)
    return values


def number(value: str, *, signed: bool = False, bits: int = 32) -> int:
    if not re.fullmatch(r"[+-]?[0-9]+", value):
        raise ValueError("Invalid number")
    n = int(value)
    bound = 2 ** (bits - int(signed))
    if not (-bound if signed else 0) <= n < bound:
        raise ValueError("Out of range")
    return n


def content(
    body: bytes, mime: str = TEXT, *, attachment: bool = False, cache: str = "no-cache"
) -> Response:
    if len(body) > 16 * 1024 * 1024:
        return Response(status=503)
    headers = {"content-type": mime, "cache-control": cache}
    if attachment:
        headers["content-disposition"] = "attachment; filename=info.txt"
    return Response(body=body, headers=headers)


def plain(body: str, *, attachment: bool = False) -> Response:
    return content(body.encode("cp1252", "replace"), attachment=attachment)


def redirect(location: str) -> Response:
    return Response(status=302, headers={"location": location})


def authenticated(db: Session, params: Params, *, chat: bool = False) -> int | None:
    pid = number(params["pid"])
    row = db.execute(
        text("""
        SELECT u.id,u.password FROM gamespy.users u JOIN gamespy.profiles p ON p.user_id=u.id
        WHERE p.id=:pid AND NOT u.deleted AND NOT u.banned
    """),
        {"pid": pid},
    ).first()
    if chat:
        proof = params["passmd5"].lower()
    else:
        uid = number(params["uid"])
        if row is None or uid != row.id or not params["ppass"]:
            return None
        proof = hashlib.md5(params["ppass"].encode(), usedforsecurity=False).hexdigest()
    if row is None or not re.fullmatch("[0-9a-f]{32}", proof):
        return None
    # UniSpy stores the GameSpy MD5 verifier in users.password.
    if not compare_digest(row.password.lower().encode(), proof.encode()):
        return None
    return pid
