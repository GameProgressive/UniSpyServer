"""RPCN-style account, presence, discovery and peer address service."""

import re
from ipaddress import IPv4Address

from backends.services import client_sessions as shared
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.sony_computer_entertainment.np_requests as fnt
from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.services.account_grants import owns
from core.contracts.sony_computer_entertainment import np_commands as api
from core.contracts.sony_computer_entertainment.np import (
    Result,
)
from core.contracts.sony_computer_entertainment.np_commands import Reply
from core.settings import runtime_options

from . import data as storage
from . import requests as req
from . import responses as res
from .friends import change, logout, presence


def _create(db: Session, payload: api.Command) -> Result:
    name, password, online, avatar, email = payload.values
    email = email.strip()
    if (
        payload.contact_budget is None
        or payload.contact_cost is None
        or not re.fullmatch(r"[^@\s]+@[^.\s@][^@\s]*\.[^@\s.]+", email)
    ):
        return Result.INVALID_INPUT
    local, domain = email.lower().split("@")
    canonical = local.partition("+")[0] + "@" + domain
    if not password or not payload.grant_envelope:
        return Result.INVALID_INPUT
    user = storage.insert_np_accounts(
        db,
        {
            "name": name,
            "contact_cost": payload.contact_cost,
            "contact_budget": payload.contact_budget,
            "online": online,
            "avatar": avatar,
            "email": email,
            "canonical": canonical,
            "salt": payload.grant_envelope,
            "digest": password,
        },
    )
    if user:
        return Result.OK
    if storage.select_np_accounts(db, {"name": name}):
        return Result.NAME_TAKEN
    return Result.EMAIL_TAKEN


def _login(db: Session, request: fnt.RequestBase, response: Reply) -> Result:
    name, password, _ = request.values
    row = storage.select_np_accounts_login(db, {"name": name}).first()
    if row is None:
        return Result.UNKNOWN_NAME
    if not shared.linked(db, "np", row.user_id) and not owns(
        password, row.account_grant
    ):
        return Result.INVALID_PASSWORD
    params = {
        "uid": row.user_id,
        "connection": request.connection_id,
        "ip": request.client_ip,
    }
    storage.delete_np_sessions(db)
    inserted = storage.insert_np_sessions(db, params)
    if not inserted:
        return Result.ONLINE
    shared.opened(db, None, domain="np", account=row.user_id)
    storage.update_np_accounts(db, params)
    response.account = (row.online_name, row.avatar_url, row.user_id)
    response.contacts = presence(db, row.user_id, row.npid, True, response)
    response.close = False
    return Result.OK


def _discover(db: Session, payload: api.Command, out: Reply) -> Result:
    com_id = payload.communication_id
    if not com_id:
        return Result.INVALID_INPUT
    target = payload.target
    if target == 0:
        return Result.INVALID_INPUT
    for entry in runtime_options.get("UNISPY_NP_SEED_SERVERS", "").split(","):
        parts = entry.strip().split(":")
        if parts[0] != com_id:
            continue
        if len(parts) not in (2, 3):
            raise ValueError("Invalid seed")
        server = int(parts[1])
        world = int(parts[2]) if len(parts) == 3 else 1
        if not 1 <= server <= 65535 or not 1 <= world <= 0xFFFFFFFF:
            raise ValueError("Invalid seed")
        storage.insert_np_worlds(db, {"id": com_id, "srv": server, "world": world})
    if target is None:
        ids = storage.select_np_worlds(db, {"id": com_id}).all()
    else:
        ids = storage.select_np_worlds_discover(db, {"id": com_id, "srv": target}).all()
    if not ids:
        storage.insert_np_worlds_discover(db, {"id": com_id, "srv": target or 1})
        ids = [1]
    out.ids = list(ids)
    return Result.OK


def _udp(db: Session, request: fnt.RequestBase) -> Reply:
    if request.uid is None or not request.client_port:
        return Reply()
    try:
        ip = IPv4Address(request.client_ip)
    except ValueError:
        return Reply()
    uid = request.uid
    # The legacy 9-byte probe has no authenticator. Require the TCP peer IP.
    valid = storage.update_np_sessions(
        db, {"uid": uid, "port": request.client_port, "ip": str(ip)}
    )
    return Reply(endpoint=(str(ip), request.client_port)) if valid else Reply()


class ServiceHandler(HandlerBase[req.RequestBase]):
    _request: req.RequestBase
    _result: api.Reply
    response: DataResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        result = self.run(self._session, self._request.data)
        self._result = (
            type(self)
            .__annotations__["_result"]
            .model_validate(result, from_attributes=True)
        )

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        out = api.Reply(close=True)
        try:
            with db.begin_nested():
                user = storage.update_np_sessions_command(
                    db, {"cid": request.connection_id}
                ).first()
                if (user is None) != self.anonymous:
                    out.result_code = Result.INVALID
                    out.close = user is None
                    return out
                out.close = user is None
                if request.malformed:
                    raise ValueError("Malformed NP request")
                out.result_code = self.execute(db, request, user, out)
            return out
        except (ValueError, SQLAlchemyError) as exc:
            result = (
                Result.MALFORMED
                if isinstance(exc, ValueError)
                else Result.STORAGE_ERROR
            )
            return api.Reply(result_code=result, close=True)

    anonymous = False

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        raise NotImplementedError


class ConnectHandler(ServiceHandler):
    _request: req.ConnectRequest
    _result: api.ConnectResult
    response: res.ConnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return Reply()


class DisconnectHandler(ServiceHandler):
    _request: req.DisconnectRequest
    _result: api.DisconnectResult
    response: res.DisconnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return logout(db, request.connection_id)


class KeepAliveHandler(ServiceHandler):
    _request: req.KeepAliveRequest
    _result: api.KeepAliveResult
    response: res.KeepAliveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        storage.update_np_sessions_handle(db, {"cid": request.connection_id})
        return Reply()


class BindAddressHandler(ServiceHandler):
    _request: req.BindAddressRequest
    _result: api.BindAddressResult
    response: res.BindAddressResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return _udp(db, request)


class LogoutHandler(ServiceHandler):
    _request: req.LogoutRequest
    _result: api.LogoutResult
    response: res.LogoutResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return api.Reply(close=True)


class LoginHandler(ServiceHandler):
    anonymous = True
    _request: req.LoginRequest
    _result: api.LoginResult
    response: res.LoginResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        return _login(db, request, out)

    def _data_operate(self) -> None:
        request = self._request.data
        if not request.envelope_lookup:
            return super()._data_operate()
        db = self._session
        row = (
            storage.select_np_accounts_login(db, {"name": request.values[0]}).first()
            if len(request.values) == 3
            else None
        )
        salt = row.grant_envelope if row else ""
        self._result = api.LoginResult(grant_envelope=salt)


class CreateAccountHandler(ServiceHandler):
    anonymous = True
    _request: req.CreateAccountRequest
    _result: api.CreateAccountResult
    response: res.CreateAccountResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        return _create(db, request)


class AddFriendHandler(ServiceHandler):
    _request: req.AddFriendRequest
    _result: api.AddFriendResult
    response: res.AddFriendResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        return change(
            db, user.user_id, user.npid, request.operation, request.values[0], out
        )


class RemoveFriendHandler(ServiceHandler):
    _request: req.RemoveFriendRequest
    _result: api.RemoveFriendResult
    response: res.RemoveFriendResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        return change(
            db, user.user_id, user.npid, request.operation, request.values[0], out
        )


class BlockUserHandler(ServiceHandler):
    _request: req.BlockUserRequest
    _result: api.BlockUserResult
    response: res.BlockUserResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        return change(
            db, user.user_id, user.npid, request.operation, request.values[0], out
        )


class UnblockUserHandler(ServiceHandler):
    _request: req.UnblockUserRequest
    _result: api.UnblockUserResult
    response: res.UnblockUserResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        return change(
            db, user.user_id, user.npid, request.operation, request.values[0], out
        )


class ListServersHandler(ServiceHandler):
    _request: req.ListServersRequest
    _result: api.ListServersResult
    response: res.ListServersResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        return _discover(db, request, out)


class ListWorldsHandler(ServiceHandler):
    _request: req.ListWorldsRequest
    _result: api.ListWorldsResult
    response: res.ListWorldsResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        return _discover(db, request, out)


class GetPeerAddressHandler(ServiceHandler):
    _request: req.GetPeerAddressRequest
    _result: api.GetPeerAddressResult
    response: res.GetPeerAddressResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        name = request.values[0]
        target = storage.select_np_sessions(
            db, {"name": name, "uid": user.user_id}
        ).first()
        if not target:
            return Result.NOT_FOUND
        out.endpoint = (
            str(target.addr) if target.udp_port else "0.0.0.0",
            target.udp_port or 0,
        )
        return Result.OK


class GetTicketHandler(ServiceHandler):
    _request: req.GetTicketRequest
    _result: api.GetTicketResult
    response: res.GetTicketResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        out.ticket_owner = (user.user_id, user.npid, storage.select_command(db))
        return Result.OK


class UnsupportedHandler(ServiceHandler):
    _request: req.UnsupportedRequest
    _result: api.UnsupportedResult
    response: res.UnsupportedResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        return Result.UNSUPPORTED


class InvalidHandler(ServiceHandler):
    _request: req.InvalidRequest
    _result: api.InvalidResult
    response: res.InvalidResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        out: Reply,
    ) -> Result:
        out.close = True
        return Result.INVALID
