"""FESL transactions over a persistent client or dedicated-server connection."""

from core.settings import runtime_options
from datetime import UTC, datetime

from sqlalchemy.orm import Session

import core.contracts.electronic_arts.fesl_requests as fnt
from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.electronic_arts import fesl_commands as api
from core.contracts.electronic_arts.commands import Reply, message

from . import account
from . import data as storage
from . import requests as req
from . import responses as res


def _hello(server: bool, domain: str, timeout: int) -> dict[str, object]:
    return {
        "domainPartition.domain": domain,
        "domainPartition.subDomain": (
            runtime_options.get("UNISPY_FESL_SERVER_SUBDOMAIN", "bfwest-server")
            if server
            else runtime_options.get("UNISPY_FESL_CLIENT_SUBDOMAIN", "bfwest-dedicated")
        ),
        "activityTimeoutSecs": timeout,
        "curTime": datetime.now(UTC).strftime("%b-%d-%Y %H:%M:%S UTC"),
        "messengerIp": runtime_options.get(
            "UNISPY_FESL_MESSENGER_HOST", "messaging.ea.com"
        ),
        "messengerPort": runtime_options.get("UNISPY_FESL_MESSENGER_PORT", "13505"),
        "theaterIp": runtime_options.get("UNISPY_FESL_THEATER_HOST", "127.0.0.1"),
        "theaterPort": (
            runtime_options.get("UNISPY_FESL_THEATER_SERVER_PORT", "18056")
            if server
            else runtime_options.get("UNISPY_FESL_THEATER_CLIENT_PORT", "18275")
        ),
    }


def _title(db: Session, domain: str, txn: str) -> dict[str, object]:
    data = storage.select_fesl_title_data(db, {"domain": domain}).mappings().first()
    if txn == "GetTelemetryToken":
        return {
            "telemetryToken": data["telemetry_token"] if data else "",
            "enabled": data["telemetry_enabled"] if data else "",
            "disabled": data["telemetry_disabled"] if data else "",
            "filters": data["telemetry_filters"] if data else "",
        }
    sites = data["ping_sites"] if data else []
    fields: dict[str, object] = {
        "minPingSitesToPing": data["min_ping_sites_to_ping"] if data else 0,
        "pingSites.[]": len(sites),
    }
    for i, site in enumerate(sites):
        for attr in ("addr", "name", "type"):
            fields[f"pingSites.{i}.{attr}"] = site[attr]
    return fields


def _timeout() -> int:
    value = int(runtime_options.get("UNISPY_FESL_ACTIVITY_TIMEOUT_SECS", "240"))
    if not 1 <= value <= 86400:
        raise ValueError("Invalid timeout")
    return value


def _lease(db: Session, request: fnt.RequestBase) -> int | None:
    return storage.insert_fesl_sessions(
        db, {"cid": request.connection_id, "timeout": _timeout()}
    )


def _transaction(
    db: Session, request: fnt.RequestBase, operation, *, goodbye: bool = False
) -> Reply:
    seq = _lease(db, request)
    if seq is None:
        return Reply(close=True)
    frame = request.frame
    assert frame is not None
    cid = request.connection_id
    fields: dict[str, object] = {"TXN": frame.get("TXN")}
    if any(k.lower() == "tid" for k in frame.fields):
        fields["TID"] = frame.tid
    fields.update(operation(db, cid, frame))
    if goodbye:
        storage.delete_fesl_sessions_2(db, {"cid": cid})
        return Reply(frames=[message("fsys", frame.identifier, fields)], close=True)
    seq = ((seq + 1) & 0xFFFFFFFF) or 1
    storage.update_fesl_sessions(db, {"seq": seq, "cid": cid})
    return Reply(frames=[message(frame.kind, 0x80000000 | seq, fields)])


def _domain() -> str:
    return runtime_options.get("UNISPY_FESL_DOMAIN", "eagames")


class ServiceHandler(HandlerBase[req.RequestBase]):
    _request: req.RequestBase
    _result: Reply
    response: DataResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        try:
            with self._session.begin_nested():
                result = self.run(self._session, self._request.data)
        except ValueError:
            result = Reply(close=self._request.data.method != "UDP")
        self._result = (
            type(self)
            .__annotations__["_result"]
            .model_validate(result, from_attributes=True)
        )

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        raise NotImplementedError


class ConnectHandler(ServiceHandler):
    _request: req.ConnectRequest
    _result: api.ConnectResult
    response: res.ConnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        storage.delete_fesl_sessions_dispatch(db)
        return Reply(close=_lease(db, request) is None)


class DisconnectHandler(ServiceHandler):
    _request: req.DisconnectRequest
    _result: api.DisconnectResult
    response: res.DisconnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        storage.delete_fesl_sessions(db, {"cid": request.connection_id})
        return Reply()


class KeepAliveHandler(ServiceHandler):
    _request: req.KeepAliveRequest
    _result: api.KeepAliveResult
    response: res.KeepAliveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        if not storage.select_fesl_sessions(db, {"cid": request.connection_id}):
            return Reply(close=True)
        return Reply()


class GetEntitlementsHandler(ServiceHandler):
    _request: req.GetEntitlementsRequest
    _result: api.GetEntitlementsResult
    response: res.GetEntitlementsResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(db, request, account.entitlements)


class GetEntitlementCountHandler(ServiceHandler):
    _request: req.GetEntitlementCountRequest
    _result: api.GetEntitlementCountResult
    response: res.GetEntitlementCountResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(db, request, account.entitlements)


class HelloHandler(ServiceHandler):
    _request: req.HelloRequest
    _result: api.HelloResult
    response: res.HelloResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(
            db,
            request,
            lambda db, cid, f: _hello(request.path == "/server", _domain(), _timeout()),
        )


class GoodbyeHandler(ServiceHandler):
    _request: req.GoodbyeRequest
    _result: api.GoodbyeResult
    response: res.GoodbyeResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(
            db,
            request,
            lambda db, cid, f: dict(reason="GOODBYE_CLIENT_NORMAL", message="n/a"),
            goodbye=True,
        )


class GetPingSitesHandler(ServiceHandler):
    _request: req.GetPingSitesRequest
    _result: api.GetPingSitesResult
    response: res.GetPingSitesResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(
            db, request, lambda db, cid, f: _title(db, _domain(), "GetPingSites")
        )


class GetTelemetryTokenHandler(ServiceHandler):
    _request: req.GetTelemetryTokenRequest
    _result: api.GetTelemetryTokenResult
    response: res.GetTelemetryTokenResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(
            db, request, lambda db, cid, f: _title(db, _domain(), "GetTelemetryToken")
        )


class LoginHandler(ServiceHandler):
    _request: req.LoginRequest
    _result: api.LoginResult
    response: res.LoginResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        if not isinstance(request, fnt.LoginRequest):
            raise ValueError("Expected a login request")
        return _transaction(
            db,
            request,
            lambda db, cid, frame: account.login(db, cid, frame, request.issued_token),
        )

    def _data_operate(self) -> None:
        request = self._request.data
        if not request.envelope_lookup:
            return super()._data_operate()
        db = self._session
        salt = (
            account.login_envelope(db, request.frame.get("name"))
            if request.frame
            else ""
        )
        self._result = api.LoginResult(grant_envelope=salt)


class GameSpyPreAuthHandler(ServiceHandler):
    _request: req.GameSpyPreAuthRequest
    _result: api.GameSpyPreAuthResult
    response: res.GameSpyPreAuthResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        if not isinstance(request, fnt.GameSpyPreAuthRequest):
            raise ValueError("Expected a partner grant request")
        return _transaction(
            db,
            request,
            lambda db, cid, frame: account.preauth(
                db, cid, frame, request.partner_grant, request.issued_token
            ),
        )


class GetPersonasHandler(ServiceHandler):
    _request: req.GetPersonasRequest
    _result: api.GetPersonasResult
    response: res.GetPersonasResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(db, request, account.personas)


class LoginPersonaHandler(ServiceHandler):
    _request: req.LoginPersonaRequest
    _result: api.LoginPersonaResult
    response: res.LoginPersonaResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(db, request, account.persona)


class GetAccountHandler(ServiceHandler):
    _request: req.GetAccountRequest
    _result: api.GetAccountResult
    response: res.GetAccountResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(db, request, account.details)


class EntitleGameHandler(ServiceHandler):
    _request: req.EntitleGameRequest
    _result: api.EntitleGameResult
    response: res.EntitleGameResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(db, request, account.entitle)


class EntitleUserHandler(ServiceHandler):
    _request: req.EntitleUserRequest
    _result: api.EntitleUserResult
    response: res.EntitleUserResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _transaction(db, request, account.entitle)
