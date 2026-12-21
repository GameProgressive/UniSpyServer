"""Medius Authentication Server. Authentication tickets survive the MAS socket."""

import time

from backends.services import client_sessions as shared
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
from backends.services.account_grants import owns
from core.contracts.sony_computer_entertainment import (
    medius_authentication_server_commands as api,
)
from core.contracts.sony_computer_entertainment.commands import Application, Reply
from core.settings import runtime_options

from . import data as storage
from . import requests as req
from . import responses as res


def _configured_grant(username: str) -> tuple[str, str] | None:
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
        name, _, prepared = entry.partition(":")
        if name.strip() == username and prepared.strip():
            grant, _, envelope = prepared.strip().partition(":")
            if not grant or not envelope:
                raise ValueError("Expected a frontend-prepared MAS account")
            return grant, envelope
    return None


def _register(
    db: Session, username: str, password: str, envelope: str, account_type: int
) -> int | None:
    if not password or not envelope:
        return None
    return storage.insert_mas_accounts(
        db,
        {
            "name": username,
            "grant": password,
            "envelope": envelope,
            "kind": account_type,
            "created": int(time.time()),
        },
    )


def _address(service: str, default_port: int) -> list:
    addr = runtime_options.get(f"UNISPY_MAS_{service}_ADDRESS", "127.0.0.1")
    port = int(runtime_options.get(f"UNISPY_MAS_{service}_PORT", str(default_port)))
    if not 0 < port <= 65535:
        raise ValueError("Invalid port")
    return [(service, addr, port)]


def _login(db: Session, ch: Channel, data: Application) -> Reply:
    def fail(outcome: str) -> Reply:
        return Reply(details=dict(outcome=outcome))

    if not ch.session_key or data.key != ch.session_key:
        return fail("invalid_session")
    if ch.account_id is not None:
        return fail("already_logged_in")
    now = int(time.time())
    ttl = int(runtime_options.get("UNISPY_MAS_SESSION_TTL_SECS", "86400"))
    if not 0 < ttl < 2**63 - now:
        return fail("invalid_credentials")
    username, password = data.name, data.password
    if not username or (not password and not shared.active()):
        return fail("invalid_credentials")
    account = storage.find_account(db, username)
    created = None
    if account is None and (configured := _configured_grant(username)):
        _register(db, username, *configured, 1)
        account = storage.find_account(db, username)
    if (
        account is None
        and password
        and runtime_options.get("UNISPY_MAS_AUTO_CREATE_ACCOUNTS", "true").lower()
        in {"1", "true", "yes", "on"}
    ):
        created = _register(db, username, password, data.grant_envelope, 1)
        # Another MAS worker may have won the race for this name.
        account = storage.find_account(db, username)
    if account is None:
        return fail("unknown_account")
    if (
        account.accountid != created
        and not shared.linked(db, "medius", account.accountid)
        and not owns(password, account.account_grant)
    ):
        return fail("access_denied")
    addresses = _address("MLS", 10078) + _address("NAT", 10070)
    ch.account_id = account.accountid
    if not data.issued_token:
        return fail("access_denied")
    shared.opened(db, None, domain="medius", account=account.accountid)
    ch.access_key = data.issued_token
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
    return Reply(
        details=dict(
            outcome="ok",
            account_id=ch.account_id,
            account_type=account.account_type,
            endpoints=addresses,
            session_key=ch.session_key,
            access_key=ch.access_key,
        )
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
        return Reply()


class BeginSessionHandler(ServiceHandler):
    _request: req.BeginSessionRequest
    _result: api.BeginSessionResult
    response: res.BeginSessionResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.malformed:
            return Reply()
        data = payload
        if not data.issued_token:
            return Reply()
        ch.session_key = data.issued_token
        return Reply(details=dict(outcome="ok", key=ch.session_key))


class ConfirmSessionHandler(ServiceHandler):
    _request: req.ConfirmSessionRequest
    _result: api.ConfirmSessionResult
    response: res.ConfirmSessionResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.malformed:
            return Reply()
        return Reply(details=dict(outcome="ok", account_id=0))


class ServerVersionHandler(ServiceHandler):
    _request: req.ServerVersionRequest
    _result: api.ServerVersionResult
    response: res.ServerVersionResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.malformed:
            return Reply()
        version = runtime_options.get(
            "UNISPY_MAS_SERVER_VERSION",
            "Medius Authentication Server Version 2.10.0009",
        )
        return Reply(details=dict(version=version))


class GetMyAddressHandler(ServiceHandler):
    _request: req.GetMyAddressRequest
    _result: api.GetMyAddressResult
    response: res.GetMyAddressResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.malformed:
            return Reply()
        return Reply(details=dict(ip=request.client_ip))


class CreateAccountHandler(ServiceHandler):
    _request: req.CreateAccountRequest
    _result: api.CreateAccountResult
    response: res.CreateAccountResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.malformed:
            return Reply()
        data = payload
        key = data.key
        if key != ch.session_key:
            return Reply(details=dict(outcome="invalid_session", account_id=0))
        name, password = data.name, data.password
        if not name or not password:
            return Reply(details=dict(outcome="account_exists", account_id=0))
        if _configured_grant(name):
            return Reply(details=dict(outcome="registration_failed", account_id=0))
        account = _register(db, name, password, data.grant_envelope, data.app)
        return Reply(
            details=dict(
                outcome="ok" if account else "registration_failed",
                account_id=account or 0,
            )
        )


class LoginHandler(ServiceHandler):
    _request: req.LoginRequest
    _result: api.LoginResult
    response: res.LoginResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.malformed:
            return Reply()
        data = payload
        return _login(db, ch, data)

    def _data_operate(self) -> None:
        request = self._request.data
        if not request.envelope_lookup:
            return super()._data_operate()
        db = self._session
        row = storage.find_account(db, request.application.name)
        salt = row.grant_envelope if row else ""
        if not row:
            salt = (_configured_grant(request.application.name) or ("", ""))[1]
        self._result = api.LoginResult(grant_envelope=salt)


class LogoutHandler(ServiceHandler):
    _request: req.LogoutRequest
    _result: api.LogoutResult
    response: res.LogoutResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.malformed:
            return Reply()
        data = payload
        key = data.key
        if key != ch.session_key and (
            ch.session_key or ch.account_id is not None or ch.access_key
        ):
            return Reply(details=dict(outcome="invalid_session", account_id=0))
        if ch.access_key:
            revoke(db, ch.access_key)
        ch.account_id = None
        ch.access_key = ""

        return Reply(details=dict(outcome="ok", account_id=0))


class EndSessionHandler(ServiceHandler):
    _request: req.EndSessionRequest
    _result: api.EndSessionResult
    response: res.EndSessionResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        if payload.malformed:
            return Reply()
        data = payload
        key = data.key
        if key != ch.session_key and (
            ch.session_key or ch.account_id is not None or ch.access_key
        ):
            return Reply(details=dict(outcome="invalid_session", account_id=0))
        if ch.access_key:
            revoke(db, ch.access_key)
        ch.account_id = None
        ch.access_key = ""
        ch.session_key = ""
        return Reply(details=dict(outcome="ok", account_id=0))
