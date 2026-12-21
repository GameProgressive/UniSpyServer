"""Medius Authentication Server. Authentication tickets survive the MAS socket."""

from core.settings import runtime_options
import re
import hmac
import secrets
import string
import time
from struct import pack

from sqlalchemy.orm import Session

import core.contracts.sony_computer_entertainment.medius_authentication_server_requests as fnt
from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.sony_computer_entertainment.medius import (
    Channel,
    load,
    revoke,
    token_hash,
)
from core.contracts.sony_computer_entertainment import (
    medius_authentication_server_commands as api,
)
from core.contracts.sony_computer_entertainment.commands import Application, record
from core.contracts.sony_computer_entertainment.commands import Reply
from core.contracts.sony_computer_entertainment.medius import fixed

from . import data as storage
from . import requests as req
from . import responses as res


def _token() -> str:
    return "".join(
        secrets.choice(string.ascii_letters + string.digits) for _ in range(16)
    )


def _valid(value: str) -> bool:
    return bool(
        re.fullmatch(r"pbkdf2_sha256\$600000\$[0-9a-f]{32}\$[0-9a-f]{64}", value)
    )


def _encoded(candidate: str) -> str:
    if not re.fullmatch("[0-9a-f]{96}", candidate):
        raise ValueError("Invalid verifier")
    return f"pbkdf2_sha256$600000${candidate[:32]}${candidate[32:]}"


def _configured_password(username: str) -> str | None:
    entries = runtime_options.get("UNISPY_MAS_USERS", "").split(",")
    path = runtime_options.get("UNISPY_MAS_USERS_FILE")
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
            candidate = password.strip()
            if not re.fullmatch("[0-9a-f]{96}", candidate):
                raise ValueError("Expected a frontend-prepared MAS account")
            return candidate
    return None


def _register(
    db: Session, username: str, password: str, account_type: int
) -> int | None:
    return storage.insert_mas_accounts(
        db,
        {
            "name": username,
            "hash": _encoded(password),
            "kind": account_type,
            "created": int(time.time()),
        },
    )


def _address(service: str, kind: int, default_port: int) -> bytes:
    addr = runtime_options.get(f"UNISPY_MAS_{service}_ADDRESS", "127.0.0.1")
    port = int(runtime_options.get(f"UNISPY_MAS_{service}_PORT", str(default_port)))
    if not 0 < port <= 65535:
        raise ValueError("Invalid port")
    return pack("<I16sH2x", kind, fixed(addr, 16), port)


def _login(db: Session, ch: Channel, data: Application) -> bytes:
    def fail(status: int) -> bytes:
        return pack("<H21s3xi168x", 0x0801, data.message_id, status)

    if not ch.session_key or data.key != ch.session_key:
        return fail(-993)
    if ch.account_id is not None:
        return fail(-997)
    now = int(time.time())
    ttl = int(runtime_options.get("UNISPY_MAS_SESSION_TTL_SECS", "86400"))
    if not 0 < ttl < 2**63 - now:
        return fail(-995)
    username, password = data.name, data.password
    if not username or not password:
        return fail(-995)
    account = storage.find_account(db, username)
    created = None
    if account is None and (configured := _configured_password(username)):
        _register(db, username, configured, 1)
        account = storage.find_account(db, username)
    if account is None and runtime_options.get(
        "UNISPY_MAS_AUTO_CREATE_ACCOUNTS", "true"
    ).lower() in {"1", "true", "yes", "on"}:
        created = _register(db, username, password, 1)
        # Another MAS worker may have won the race for this name.
        account = storage.find_account(db, username)
    if account is None:
        return fail(-998)
    if account.accountid != created and not hmac.compare_digest(
        _encoded(password), account.password
    ):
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
            data.message_id,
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


class ServiceHandler(HandlerBase[req.RequestBase]):
    _request: req.RequestBase
    _result: api.Reply
    response: DataResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        reply = self.run(self._session, self._request.data)
        self._result = (
            type(self)
            .__annotations__["_result"]
            .model_validate(reply, from_attributes=True)
        )

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        channel = load(db, request, "mas")
        if not channel.established:
            return Reply(close=True)

        try:
            result = self.execute(db, request, channel, request.application)
        except ValueError:
            channel.drop(db)
            return Reply(close=True)
        channel.save(db)
        return result

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        raise NotImplementedError


def _status(data: Application, result: int = 0) -> bytes:
    return pack("<H21s3xi", data.code + 0x100, data.message_id, result)


class ConnectHandler(ServiceHandler):
    _request: req.ConnectRequest
    _result: api.ConnectResult
    response: res.ConnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        ch = load(db, request, "mas")
        ch.save(db)
        return api.Reply(client_index=ch.client_index, count=ch.count)


class DisconnectHandler(ServiceHandler):
    _request: req.DisconnectRequest
    _result: api.DisconnectResult
    response: res.DisconnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        ch = load(db, request, "mas")
        ch.drop(db)
        return Reply()


class KeepAliveHandler(ServiceHandler):
    _request: req.KeepAliveRequest
    _result: api.KeepAliveResult
    response: res.KeepAliveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        load(db, request, "mas")
        return Reply()


class AuthorizeHandler(ServiceHandler):
    _request: req.AuthorizeRequest
    _result: api.AuthorizeResult
    response: res.AuthorizeResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        ch = load(db, request, "mas")
        if ch.established:
            return Reply(close=True)
        ch.established = True
        ch.app_id = request.app_id
        ch.version = request.version
        result = Reply()
        ch.save(db)
        return result


class EchoHandler(ServiceHandler):
    _request: req.EchoRequest
    _result: api.EchoResult
    response: res.EchoResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return Reply(records=[record(5, request.payload)])


class BeginSessionHandler(ServiceHandler):
    _request: req.BeginSessionRequest
    _result: api.BeginSessionResult
    response: res.BeginSessionResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.size < 30:
            return Reply()
        data = payload
        ch.session_key = _token()
        return Reply(
            records=[record(10, _status(data) + fixed(ch.session_key, 17) + bytes(3))]
        )


class ConfirmSessionHandler(ServiceHandler):
    _request: req.ConfirmSessionRequest
    _result: api.ConfirmSessionResult
    response: res.ConfirmSessionResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.size < 50:
            return Reply()
        data = payload
        return Reply(records=[record(10, _status(data))])


class ServerVersionHandler(ServiceHandler):
    _request: req.ServerVersionRequest
    _result: api.ServerVersionResult
    response: res.ServerVersionResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.size < 40:
            return Reply()
        data = payload
        mid = data.message_id
        version = runtime_options.get(
            "UNISPY_MAS_SERVER_VERSION",
            "Medius Authentication Server Version 2.10.0009",
        )
        return Reply(records=[record(10, pack("<H", 34561) + mid + fixed(version, 56))])


class GetMyAddressHandler(ServiceHandler):
    _request: req.GetMyAddressRequest
    _result: api.GetMyAddressResult
    response: res.GetMyAddressResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.size < 40:
            return Reply()
        data = payload
        mid = data.message_id
        return Reply(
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
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.size < 110:
            return Reply()
        data = payload
        key = data.key
        if key != ch.session_key:
            return Reply(records=[record(10, _status(data, -993) + bytes(4))])
        name, password = data.name, data.password
        if not name or not password:
            return Reply(records=[record(10, _status(data, -994) + bytes(4))])
        if _configured_password(name):
            return Reply(records=[record(10, _status(data, -999) + bytes(4))])
        account = _register(db, name, password, data.app)
        return Reply(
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
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.size < 104:
            return Reply()
        data = payload
        return Reply(records=[record(10, _login(db, ch, data))])

    def _data_operate(self) -> None:
        request = self._request.data
        if not request.salt_lookup:
            return super()._data_operate()
        db = self._session
        row = storage.find_account(db, request.application.name)
        salt = row.password.split("$")[2] if row and _valid(row.password) else ""
        if not row:
            salt = (_configured_password(request.application.name) or "")[:32]
        self._result = api.LoginResult(password_salt=salt)


class LogoutHandler(ServiceHandler):
    _request: req.LogoutRequest
    _result: api.LogoutResult
    response: res.LogoutResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.size < 40:
            return Reply()
        data = payload
        key = data.key
        if key != ch.session_key and (
            ch.session_key or ch.account_id is not None or ch.access_key
        ):
            return Reply(records=[record(10, _status(data, -993))])
        if ch.access_key:
            revoke(db, ch.access_key)
        ch.account_id = None
        ch.access_key = ""

        return Reply(records=[record(10, _status(data))])


class EndSessionHandler(ServiceHandler):
    _request: req.EndSessionRequest
    _result: api.EndSessionResult
    response: res.EndSessionResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.size < 40:
            return Reply()
        data = payload
        key = data.key
        if key != ch.session_key and (
            ch.session_key or ch.account_id is not None or ch.access_key
        ):
            return Reply(records=[record(10, _status(data, -993))])
        if ch.access_key:
            revoke(db, ch.access_key)
        ch.account_id = None
        ch.access_key = ""
        ch.session_key = ""
        return Reply(records=[record(10, _status(data))])
