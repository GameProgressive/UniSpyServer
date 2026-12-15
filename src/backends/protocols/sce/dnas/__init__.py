"""Regional DNAS endpoints for registered titles and operator catalogs."""

import os
import re
from hashlib import sha256

from cryptography.exceptions import InvalidTag, UnsupportedAlgorithm
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.contracts.gateway import Request, Response
from core.contracts.sce import dnas

from . import admin, keys


def _text(status: int, message: str) -> Response:
    return Response(
        status=status,
        body=message.encode(),
        headers={"content-type": "text/plain; charset=utf-8"},
    )


def _connect(db: Session, request: Request, region: str, title: bytes) -> bytes | None:
    row = db.execute(
        text("""
        SELECT title_id,token_prefix,sealed_key FROM sce.dnas_titles
        WHERE title_id=:id AND enabled FOR SHARE
    """),
        {"id": title.hex()},
    ).first()
    if not row or not os.getenv("UNISPY_SCE_DNAS_MASTER_SEED_FILE"):
        return None
    key = keys.resolve(row.title_id, bytes(row.sealed_key) if row.sealed_key else None)
    response, token, challenge = dnas.connect(
        request.body, keys.material(generated=True), key, row.token_prefix
    )
    db.execute(text("DELETE FROM sce.dnas_sessions WHERE expires_at<=now()"))
    db.execute(
        text("""
        INSERT INTO sce.dnas_sessions(token_hash,region,client_ip,title_id,challenge)
        VALUES (:hash,:region,:ip,:title,:echo)
        ON CONFLICT (token_hash,region,client_ip) DO UPDATE SET
            title_id=excluded.title_id, challenge=excluded.challenge, expires_at=excluded.expires_at
    """),
        {
            "hash": sha256(token).digest(),
            "region": region,
            "ip": request.client_ip,
            "title": row.title_id,
            "echo": challenge,
        },
    )
    return response


def _others(db: Session, request: Request, region: str) -> bytes | None:
    body = request.body
    short = len(body) < 0xB8
    if short and (len(body) < 0x24 or body[:4] not in dnas.OTHERS[1:]):
        return None
    # Short-form follow-ups have no token. Match a live challenge from the same peer.
    match = "s.challenge=:value" if short else "s.token_hash=:value"
    value = body[4:0x24] if short else sha256(body[0x38:0x40]).digest()
    echo = db.scalar(
        text(f"""
        SELECT s.challenge FROM sce.dnas_sessions s JOIN sce.dnas_titles t USING(title_id)
        WHERE {match} AND region=:region AND client_ip=CAST(:ip AS inet)
            AND expires_at>now() AND t.enabled LIMIT 1
    """),
        {"region": region, "ip": request.client_ip, "value": value},
    )
    if echo is None:
        return None
    tail = (
        keys.material(short=True).short_tail
        if short and body[:4] == dnas.OTHERS[2]
        else None
    )
    return dnas.others(body, bytes(echo), tail)


def _select(db: Session, request: Request, region: str, endpoint: str) -> bytes | None:
    body = request.body
    connect = endpoint == "connect"
    if len(body) < (0x134 if connect else 0x23):
        return None
    title = body[0x2C:0x34] if connect else body[0x1B:0x23]
    if connect and body[:4] in dnas.CONNECT:
        generated = _connect(db, request, region, title)
        if generated:
            return generated
    if not connect and body[:4] in dnas.OTHERS:
        follow_up = _others(db, request, region)
        if follow_up:
            return follow_up
    template = db.scalar(
        text("""
        SELECT body FROM sce.dnas_responses WHERE region=:region AND endpoint=:endpoint
            AND title_auth_id=:title AND request_kind=:kind
    """),
        {"region": region, "endpoint": endpoint, "title": title, "kind": body[:4]},
    )
    if template is None:
        return None
    return (
        dnas.wrap(body, bytes(template), keys.material())
        if connect
        else bytes(template)
    )


def _route(db: Session, request: Request) -> Response:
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
    body = _select(db, request, region, endpoint.removeprefix("i-"))
    if body is None:
        body = db.scalar(text("SELECT body FROM sce.dnas_error_response"))
    if body is None:
        return _text(503, "service unavailable")
    return Response(headers={"content-type": "image/gif"}, body=bytes(body))


def handle(db: Session, request: Request) -> Response:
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
