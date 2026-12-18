"""Arcade response and legacy profile authentication helpers."""

import hashlib
import re
from hmac import compare_digest

from sqlalchemy.orm import Session

from backends.services import game_auth
from core.contracts.gamespy.arcade_results import ArcadeResult

from . import data as storage

TEXT = "text/plain; charset=Windows-1252"
Params = dict[str, str]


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
) -> ArcadeResult:
    if len(body) > 16 * 1024 * 1024:
        return ArcadeResult(status=503)
    headers = {"content-type": mime, "cache-control": cache}
    if attachment:
        headers["content-disposition"] = "attachment; filename=info.txt"
    return ArcadeResult(body=body, headers=headers)


def plain(body: str, *, attachment: bool = False) -> ArcadeResult:
    return content(body.encode("cp1252", "replace"), attachment=attachment)


def redirect(location: str) -> ArcadeResult:
    return ArcadeResult(status=302, headers={"location": location})


def authenticated(db: Session, params: Params, *, chat: bool = False) -> int | None:
    pid = number(params["pid"])
    row = storage.select_users(db, {"pid": pid}).first()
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
    if not game_auth.allows_password(row.password) or not compare_digest(
        row.password.lower().encode(), proof.encode()
    ):
        return None
    return pid
