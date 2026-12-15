"""RPCN-style account, presence, discovery and peer address service."""

import hashlib
import hmac
import os
import re
import secrets
import struct
from ipaddress import IPv4Address

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.contracts.gateway import Request, Response
from core.contracts.sce.np import (
    GREETING,
    HEADER,
    MAX_PAYLOAD,
    Result,
    names,
    packet,
    string,
    ticket,
)

from .friends import change, logout, presence


def _digest(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


def _create(db: Session, payload: bytes) -> Result:
    name, password, online, avatar, email = names(payload, 5)
    email = email.strip()
    if (
        not re.fullmatch(r"[a-zA-Z0-9_-]{3,16}", name)
        or not 3 <= len(online.encode()) <= 16
        or not all(c.isalpha() or c in "-_0123456789" for c in online)
        or len(string(online)) + len(string(avatar)) + 25 > MAX_PAYLOAD
        or not re.fullmatch(r"[^@\s]+@[^.\s@][^@\s]*\.[^@\s.]+", email)
        or len(email.encode()) > 320
    ):
        return Result.INVALID_INPUT
    local, domain = email.lower().split("@")
    canonical = local.partition("+")[0] + "@" + domain
    salt = secrets.token_bytes(16)
    user = db.scalar(
        text("""
        INSERT INTO sce.np_accounts(npid,online_name,avatar_url,email,email_check,password_salt,password_hash)
        VALUES (:name,:online,:avatar,:email,:canonical,:salt,:digest)
        ON CONFLICT DO NOTHING RETURNING user_id
    """),
        {
            "name": name,
            "online": online,
            "avatar": avatar,
            "email": email,
            "canonical": canonical,
            "salt": salt,
            "digest": _digest(password, salt),
        },
    )
    if user:
        return Result.OK
    if db.scalar(
        text("SELECT 1 FROM sce.np_accounts WHERE lower(npid)=lower(:name)"),
        {"name": name},
    ):
        return Result.NAME_TAKEN
    return Result.EMAIL_TAKEN


def _login(db: Session, request: Request, payload: bytes, response: Response) -> bytes:
    name, password, _ = names(payload, 3, allow_last_empty=True)
    row = db.execute(
        text("SELECT * FROM sce.np_accounts WHERE lower(npid)=lower(:name)"),
        {"name": name},
    ).first()
    if row is None:
        return bytes([Result.UNKNOWN_NAME])
    if not hmac.compare_digest(
        bytes(row.password_hash), _digest(password, bytes(row.password_salt))
    ):
        return bytes([Result.INVALID_PASSWORD])
    params = {
        "uid": row.user_id,
        "connection": request.connection_id,
        "ip": request.client_ip,
    }
    db.execute(text("DELETE FROM sce.np_sessions WHERE expires_at<=now()"))
    inserted = db.scalar(
        text("""
        INSERT INTO sce.np_sessions(user_id,connection_id,client_ip)
        VALUES (:uid,:connection,:ip) ON CONFLICT DO NOTHING RETURNING user_id
    """),
        params,
    )
    if not inserted:
        return bytes([Result.ONLINE])
    db.execute(
        text("UPDATE sce.np_accounts SET last_login_at=now() WHERE user_id=:uid"),
        params,
    )
    account = (
        string(row.online_name)
        + string(row.avatar_url)
        + struct.pack("<q", row.user_id)
    )
    contacts = presence(db, row.user_id, row.npid, True, response)
    response.close = False
    return b"\0" + account + contacts


def _discover(db: Session, command: int, payload: bytes) -> bytes:
    if len(payload) < (9 if command == 8 else 11):
        raise ValueError("Missing communication ID")
    com_id = payload[:9].partition(b"\0")[0].decode("ascii")
    if not com_id:
        return bytes([Result.INVALID_INPUT])
    target = struct.unpack_from("<H", payload, 9)[0] if command == 9 else None
    if target == 0:
        return bytes([Result.INVALID_INPUT])
    for entry in os.getenv("UNISPY_NP_SEED_SERVERS", "").split(","):
        parts = entry.strip().split(":")
        if parts[0] != com_id:
            continue
        if len(parts) not in (2, 3):
            raise ValueError("Invalid seed")
        server = int(parts[1])
        world = int(parts[2]) if len(parts) == 3 else 1
        if not 1 <= server <= 65535 or not 1 <= world <= 0xFFFFFFFF:
            raise ValueError("Invalid seed")
        db.execute(
            text(
                "INSERT INTO sce.np_worlds VALUES (:id,:srv,:world) ON CONFLICT DO NOTHING"
            ),
            {"id": com_id, "srv": server, "world": world},
        )
    if target is None:
        ids = db.scalars(
            text(
                "SELECT DISTINCT server_id FROM sce.np_worlds WHERE com_id=:id ORDER BY server_id LIMIT 32760"
            ),
            {"id": com_id},
        ).all()
        prefix, integer = "H", "H"
    else:
        ids = db.scalars(
            text(
                "SELECT world_id FROM sce.np_worlds WHERE com_id=:id AND server_id=:srv ORDER BY world_id LIMIT 16380"
            ),
            {"id": com_id, "srv": target},
        ).all()
        prefix, integer = "I", "I"
    if not ids:
        db.execute(
            text(
                "INSERT INTO sce.np_worlds VALUES (:id,:srv,1) ON CONFLICT DO NOTHING"
            ),
            {"id": com_id, "srv": target or 1},
        )
        ids = [1]
    return struct.pack(f"<x{prefix}{len(ids)}{integer}", len(ids), *ids)


def _udp(db: Session, request: Request) -> Response:
    if len(request.body) != 9 or request.body[0] != 1 or not request.client_port:
        return Response()
    try:
        ip = IPv4Address(request.client_ip)
    except ValueError:
        return Response()
    uid = struct.unpack_from("<q", request.body, 1)[0]
    # The legacy 9-byte probe has no authenticator. Require the TCP peer IP.
    valid = db.scalar(
        text("""
        UPDATE sce.np_sessions SET udp_port=:port
        WHERE user_id=:uid AND expires_at>now() AND client_ip=CAST(:ip AS inet)
        RETURNING user_id
    """),
        {"uid": uid, "port": request.client_port, "ip": str(ip)},
    )
    return (
        Response(body=struct.pack(">xx4sH", ip.packed, request.client_port))
        if valid
        else Response()
    )


def _command(
    db: Session, request: Request, cmd: int, payload: bytes, out: Response
) -> bytes:
    out.close = True
    if cmd == 1:
        return b""
    user = db.execute(
        text("""
        UPDATE sce.np_sessions s SET expires_at=now()+interval '6 minutes'
        FROM sce.np_accounts a WHERE s.connection_id=:cid
            AND a.user_id=s.user_id AND s.expires_at>now() RETURNING s.user_id,a.npid
    """),
        {"cid": request.connection_id},
    ).first()
    if user is None:
        if cmd == 2:
            return bytes([_create(db, payload)])
        if cmd == 0:
            return _login(db, request, payload, out)
        return bytes([Result.INVALID])
    out.close = False
    if cmd in (4, 5, 6, 7):
        return change(db, user.user_id, user.npid, cmd, names(payload, 1)[0], out)
    if cmd in (8, 9):
        return _discover(db, cmd, payload)
    if cmd == 21:
        name = names(payload, 1)[0]
        if len(name.encode()) > 16:
            raise ValueError("Name too long")
        target = db.execute(
            text("""
            SELECT host(s.client_ip) AS addr,s.udp_port
            FROM sce.np_sessions s JOIN sce.np_accounts a USING(user_id)
            WHERE lower(a.npid)=lower(:name) AND s.expires_at>now()
              AND NOT EXISTS(SELECT FROM sce.np_relationships r WHERE blocked
                AND (sender,recipient) IN ((:uid,s.user_id),(s.user_id,:uid)))
        """),
            {"name": name, "uid": user.user_id},
        ).first()
        if not target:
            return bytes([Result.NOT_FOUND])
        address = IPv4Address(target.addr).packed if target.udp_port else bytes(4)
        return struct.pack("<x4sH", address, target.udp_port)
    if cmd == 22:
        service, _, raw = payload.partition(b"\0")
        if (
            not service
            or len(raw) < 4
            or struct.unpack_from("<I", raw)[0] != len(raw) - 4
        ):
            raise ValueError("Bad service or cookie")
        serial = db.scalar(text("SELECT nextval('sce.np_ticket_serial')"))
        try:
            blob = ticket(user.user_id, user.npid, service, raw[4:], serial)
            if len(blob) > MAX_PAYLOAD - 5:
                raise ValueError("Ticket too large")
        except (ValueError, struct.error):
            out.close = True
            return bytes([Result.INVALID_INPUT])
        return struct.pack("<xI", len(blob)) + blob
    if 10 <= cmd <= 20 or cmd == 23:
        return bytes([Result.UNSUPPORTED])
    out.close = True
    return bytes([Result.INVALID])


def handle(db: Session, request: Request) -> Response:
    if request.method == "UDP":
        return _udp(db, request)
    if not request.connection_id:
        return Response(close=True)
    if request.method == "OPEN":
        return Response(body=GREETING)
    if request.method == "CLOSE":
        return logout(db, request.connection_id)
    if request.method == "TICK":
        db.execute(
            text(
                "UPDATE sce.np_sessions SET expires_at=now()+interval '6 minutes' WHERE connection_id=:cid AND expires_at>now()"
            ),
            {"cid": request.connection_id},
        )
        return Response()
    if request.method != "TCP" or len(request.body) < HEADER.size:
        return Response(close=True)
    kind, cmd, length, seq = HEADER.unpack_from(request.body)
    if kind != 0 or len(request.body) != length:
        return Response(close=True)
    out = Response()
    try:
        with db.begin_nested():
            payload = _command(db, request, cmd, request.body[HEADER.size :], out)
            out.body = packet(1, cmd, seq, payload) + out.body
        return out
    except (ValueError, SQLAlchemyError) as exc:
        result = (
            Result.MALFORMED if isinstance(exc, ValueError) else Result.STORAGE_ERROR
        )
        return Response(body=packet(1, cmd, seq, bytes([result])), close=True)
