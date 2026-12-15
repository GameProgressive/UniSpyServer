"""Medius Authentication Server. Authentication tickets survive the MAS socket."""

import hashlib
import hmac
import os
import secrets
import string
import time
from struct import pack, unpack_from

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.sce.medius import Channel, process, revoke, token_hash
from core.contracts.gateway import Request, Response
from core.contracts.sce.medius import cstr, fixed

from . import data as storage
from .requests import MASRequest
from .responses import MASResponse


def _token() -> str:
    return "".join(
        secrets.choice(string.ascii_letters + string.digits) for _ in range(16)
    )


def _password(password: str, salt: bytes) -> str:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return f"pbkdf2_sha256$600000${salt.hex()}${digest.hex()}"


def _verify(password: str, encoded: str) -> bool:
    if not encoded.startswith("pbkdf2_sha256$600000$"):
        return False
    salt = bytes.fromhex(encoded.split("$")[2])
    return hmac.compare_digest(_password(password, salt), encoded)


def _configured_password(username: str) -> str | None:
    entries = os.getenv("UNISPY_MAS_USERS", "").split(",")
    path = os.getenv("UNISPY_MAS_USERS_FILE")
    if path:
        try:
            with open(path, encoding="utf-8") as file:
                entries.extend(
                    line.strip() for line in file if not line.lstrip().startswith("#")
                )
        except OSError as exc:
            raise ValueError("MAS account file unavailable") from exc
    for entry in entries:
        name, _, password = entry.partition(":")
        if name.strip() == username and password.strip():
            return password.strip()
    return None


def _register(
    db: Session, username: str, password: str, account_type: int
) -> int | None:
    return storage.insert_mas_accounts(
        db,
        {
            "name": username,
            "hash": _password(password, secrets.token_bytes(16)),
            "kind": account_type,
            "created": int(time.time()),
        },
    )


def _address(service: str, kind: int, default_port: int) -> bytes:
    addr = os.getenv(f"UNISPY_MAS_{service}_ADDRESS", "127.0.0.1")
    port = int(os.getenv(f"UNISPY_MAS_{service}_PORT", str(default_port)))
    if not 0 < port <= 65535:
        raise ValueError("Invalid port")
    return pack("<I16sH2x", kind, fixed(addr, 16), port)


def _login(db: Session, ch: Channel, data: bytes) -> bytes:
    def fail(status: int) -> bytes:
        return pack("<H21s3xi168x", 0x0801, data[2:23], status)

    if not ch.session_key or cstr(data[23:40]) != ch.session_key:
        return fail(-993)
    if ch.account_id is not None:
        return fail(-997)
    now = int(time.time())
    ttl = int(os.getenv("UNISPY_MAS_SESSION_TTL_SECS", "86400"))
    if not 0 < ttl < 2**63 - now:
        return fail(-995)
    username, password = cstr(data[40:72]), cstr(data[72:104])
    if not username or not password:
        return fail(-995)
    lookup = text(
        "SELECT accountid, password, account_type FROM sce.mas_accounts WHERE username=:name"
    )
    account = storage.query_login(db, lookup, {"name": username}).one_or_none()
    created = None
    if account is None and (configured := _configured_password(username)):
        _register(db, username, configured, 1)
        account = storage.query_login_login(
            db, lookup, {"name": username}
        ).one_or_none()
    if account is None and os.getenv(
        "UNISPY_MAS_AUTO_CREATE_ACCOUNTS", "true"
    ).lower() in {"1", "true", "yes", "on"}:
        created = _register(db, username, password, 1)
        # Another MAS worker may have won the race for this name.
        account = storage.query_login_2(db, lookup, {"name": username}).one_or_none()
    if account is None:
        return fail(-998)
    if account.accountid != created and not _verify(password, account.password):
        return fail(-978)
    addresses = _address("MLS", 1, 10078) + _address("NAT", 3, 10070)
    ch.account_id = account.accountid
    ch.access_key = _token()
    storage.update_mas_accounts(db, {"now": now, "id": ch.account_id})
    storage.delete_mas_sessions(db, {"now": now})
    storage.insert_mas_sessions(
        db,
        {
            "token": token_hash(ch.access_key),
            "id": ch.account_id,
            "app": ch.app_id,
            "key": ch.session_key,
            "expiry": now + ttl,
        },
    )
    return (
        pack(
            "<H21s3xiiiii",
            0x0801,
            data[2:23],
            0,
            ch.account_id,
            account.account_type,
            0,
            1,
        )
        + addresses
        + bytes(68)
        + fixed(ch.session_key, 17)
        + fixed(ch.access_key, 17)
        + bytes(2)
    )


def handle_app(db: Session, ch: Channel, request: Request, data: bytes) -> list[bytes]:
    if len(data) < 23:
        return []
    tag = unpack_from("<H", data)[0]
    mid = data[2:23]

    def status(result: int = 0) -> bytes:
        return pack("<H21s3xi", tag + 0x100, mid, result)

    if tag == 0x0301 and len(data) >= 30:
        ch.session_key = _token()
        return [status() + fixed(ch.session_key, 17) + bytes(3)]
    if tag == 0xA301 and len(data) >= 50:
        return [status()]
    if len(data) < 40:
        return []
    if tag == 0x8601:
        version = os.getenv(
            "UNISPY_MAS_SERVER_VERSION",
            "Medius Authentication Server Version 2.10.0009",
        )
        return [pack("<H", 0x8701) + mid + fixed(version, 56)]
    if tag == 0x1B01:
        return [pack("<H", 0x1C01) + mid + fixed(request.client_ip, 20) + bytes(7)]
    key = cstr(data[23:40])
    if tag == 0x0901 and len(data) >= 110:
        if key != ch.session_key:
            return [status(-993) + bytes(4)]
        name, password = cstr(data[46:78]), cstr(data[78:110])
        if not name or not password:
            return [status(-994) + bytes(4)]
        if _configured_password(name):
            return [status(-999) + bytes(4)]
        account = _register(db, name, password, unpack_from("<i", data, 42)[0])
        return [status(0 if account else -999) + pack("<i", account or 0)]
    if tag == 0x0701 and len(data) >= 104:
        return [_login(db, ch, data)]
    if tag in (0x1501, 0x0501):
        if key != ch.session_key and (
            ch.session_key or ch.account_id is not None or ch.access_key
        ):
            return [status(-993)]
        if ch.access_key:
            revoke(db, ch.access_key)
        ch.account_id = None
        ch.access_key = ""
        if tag == 0x0501:
            ch.session_key = ""
        return [status()]
    # DNAS signature posts and unsupported commands are one-way.
    return []


class MASHandler(HandlerBase[MASRequest]):
    _request: MASRequest
    _result: Response
    response: MASResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request)

    def _process(self, db: Session, request: MASRequest) -> Response:
        return process(db, request, "mas", handle_app)
