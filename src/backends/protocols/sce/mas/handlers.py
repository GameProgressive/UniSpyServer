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

from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.sce.medius import Channel, load, revoke, token_hash
from core.contracts.sce import mas_commands as api
from core.contracts.sce.commands import Reply as Response
from core.contracts.sce.commands import record
from core.contracts.sce.medius import cstr, fixed

from . import data as storage
from . import requests as req
from . import responses as res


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


class ServiceHandler(HandlerBase[req.Packet]):
    _request: req.Packet
    _result: api.Reply
    response: DataResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        reply = self.run(self._session, self._request)
        self._result = (
            type(self)
            .__annotations__["_result"]
            .model_validate(reply, from_attributes=True)
        )

    def run(self, db: Session, request: req.Packet) -> Response:
        channel = load(db, request, "mas")
        if not channel.established:
            return Response(close=True)

        try:
            result = self.execute(db, request, channel, request.data.payload)
        except ValueError:
            channel.drop(db)
            return Response(close=True)
        channel.save(db)
        return result

    def execute(
        self, db: Session, request: req.Packet, ch: Channel, payload: bytes
    ) -> Response:
        raise NotImplementedError


def _status(data: bytes, result: int = 0) -> bytes:
    return pack("<H21s3xi", unpack_from("<H", data)[0] + 0x100, data[2:23], result)


class ConnectHandler(ServiceHandler):
    _request: req.ConnectRequest
    _result: api.ConnectResult
    response: res.ConnectResponse

    def run(self, db: Session, request: req.Packet) -> Response:
        ch = load(db, request, "mas")
        ch.save(db)
        return api.Reply(client_index=ch.client_index, count=ch.count)


class DisconnectHandler(ServiceHandler):
    _request: req.DisconnectRequest
    _result: api.DisconnectResult
    response: res.DisconnectResponse

    def run(self, db: Session, request: req.Packet) -> Response:
        ch = load(db, request, "mas")
        ch.drop(db)
        return Response()


class KeepAliveHandler(ServiceHandler):
    _request: req.KeepAliveRequest
    _result: api.KeepAliveResult
    response: res.KeepAliveResponse

    def run(self, db: Session, request: req.Packet) -> Response:
        load(db, request, "mas")
        return Response()


class AuthorizeHandler(ServiceHandler):
    _request: req.AuthorizeRequest
    _result: api.AuthorizeResult
    response: res.AuthorizeResponse

    def run(self, db: Session, request: req.Packet) -> Response:
        ch = load(db, request, "mas")
        if ch.established:
            return Response(close=True)
        ch.established = True
        ch.app_id = request.data.app_id
        ch.version = request.data.version
        result = Response()
        ch.save(db)
        return result


class EchoHandler(ServiceHandler):
    _request: req.EchoRequest
    _result: api.EchoResult
    response: res.EchoResponse

    def execute(
        self, db: Session, request: req.Packet, ch: Channel, payload: bytes
    ) -> Response:
        return Response(records=[record(5, payload)])


class BeginSessionHandler(ServiceHandler):
    _request: req.BeginSessionRequest
    _result: api.BeginSessionResult
    response: res.BeginSessionResponse

    def execute(
        self, db: Session, request: req.Packet, ch: Channel, payload: bytes
    ) -> Response:
        if len(payload) < 30:
            return Response()
        data = payload
        ch.session_key = _token()
        return Response(
            records=[record(10, _status(data) + fixed(ch.session_key, 17) + bytes(3))]
        )


class ConfirmSessionHandler(ServiceHandler):
    _request: req.ConfirmSessionRequest
    _result: api.ConfirmSessionResult
    response: res.ConfirmSessionResponse

    def execute(
        self, db: Session, request: req.Packet, ch: Channel, payload: bytes
    ) -> Response:
        if len(payload) < 50:
            return Response()
        data = payload
        return Response(records=[record(10, _status(data))])


class ServerVersionHandler(ServiceHandler):
    _request: req.ServerVersionRequest
    _result: api.ServerVersionResult
    response: res.ServerVersionResponse

    def execute(
        self, db: Session, request: req.Packet, ch: Channel, payload: bytes
    ) -> Response:
        if len(payload) < 40:
            return Response()
        data = payload
        mid = data[2:23]
        version = os.getenv(
            "UNISPY_MAS_SERVER_VERSION",
            "Medius Authentication Server Version 2.10.0009",
        )
        return Response(
            records=[record(10, pack("<H", 34561) + mid + fixed(version, 56))]
        )


class GetMyAddressHandler(ServiceHandler):
    _request: req.GetMyAddressRequest
    _result: api.GetMyAddressResult
    response: res.GetMyAddressResponse

    def execute(
        self, db: Session, request: req.Packet, ch: Channel, payload: bytes
    ) -> Response:
        if len(payload) < 40:
            return Response()
        data = payload
        mid = data[2:23]
        return Response(
            records=[
                record(
                    10, pack("<H", 7169) + mid + fixed(request.client_ip, 20) + bytes(7)
                )
            ]
        )


class CreateAccountHandler(ServiceHandler):
    _request: req.CreateAccountRequest
    _result: api.CreateAccountResult
    response: res.CreateAccountResponse

    def execute(
        self, db: Session, request: req.Packet, ch: Channel, payload: bytes
    ) -> Response:
        if len(payload) < 110:
            return Response()
        data = payload
        key = cstr(data[23:40])
        if key != ch.session_key:
            return Response(records=[record(10, _status(data, -993) + bytes(4))])
        name, password = cstr(data[46:78]), cstr(data[78:110])
        if not name or not password:
            return Response(records=[record(10, _status(data, -994) + bytes(4))])
        if _configured_password(name):
            return Response(records=[record(10, _status(data, -999) + bytes(4))])
        account = _register(db, name, password, unpack_from("<i", data, 42)[0])
        return Response(
            records=[
                record(
                    10, _status(data, 0 if account else -999) + pack("<i", account or 0)
                )
            ]
        )


class LoginHandler(ServiceHandler):
    _request: req.LoginRequest
    _result: api.LoginResult
    response: res.LoginResponse

    def execute(
        self, db: Session, request: req.Packet, ch: Channel, payload: bytes
    ) -> Response:
        if len(payload) < 104:
            return Response()
        data = payload
        return Response(records=[record(10, _login(db, ch, data))])


class LogoutHandler(ServiceHandler):
    _request: req.LogoutRequest
    _result: api.LogoutResult
    response: res.LogoutResponse

    def execute(
        self, db: Session, request: req.Packet, ch: Channel, payload: bytes
    ) -> Response:
        if len(payload) < 40:
            return Response()
        data = payload
        key = cstr(data[23:40])
        if key != ch.session_key and (
            ch.session_key or ch.account_id is not None or ch.access_key
        ):
            return Response(records=[record(10, _status(data, -993))])
        if ch.access_key:
            revoke(db, ch.access_key)
        ch.account_id = None
        ch.access_key = ""

        return Response(records=[record(10, _status(data))])


class EndSessionHandler(ServiceHandler):
    _request: req.EndSessionRequest
    _result: api.EndSessionResult
    response: res.EndSessionResponse

    def execute(
        self, db: Session, request: req.Packet, ch: Channel, payload: bytes
    ) -> Response:
        if len(payload) < 40:
            return Response()
        data = payload
        key = cstr(data[23:40])
        if key != ch.session_key and (
            ch.session_key or ch.account_id is not None or ch.access_key
        ):
            return Response(records=[record(10, _status(data, -993))])
        if ch.access_key:
            revoke(db, ch.access_key)
        ch.account_id = None
        ch.access_key = ""
        ch.session_key = ""
        return Response(records=[record(10, _status(data))])
