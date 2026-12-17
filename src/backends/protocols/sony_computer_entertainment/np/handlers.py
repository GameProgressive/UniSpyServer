"""RPCN-style account, presence, discovery and peer address service."""

from core.settings import runtime_options
import hashlib
import hmac
import re
import secrets
import struct
from ipaddress import IPv4Address

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.sony_computer_entertainment.np_requests as fnt
from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gateway import Request
from core.contracts.sony_computer_entertainment import np_commands as api
from core.contracts.sony_computer_entertainment.np import (
    MAX_PAYLOAD,
    Result,
    string,
    ticket,
)
from core.contracts.sony_computer_entertainment.np_commands import Reply as Response

from . import data as storage
from . import requests as req
from . import responses as res
from .friends import change, logout, presence


def _digest(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


def _create(db: Session, payload: api.Command) -> Result:
    name, password, online, avatar, email = payload.values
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
    user = storage.insert_np_accounts(
        db,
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
    if storage.select_np_accounts(db, {"name": name}):
        return Result.NAME_TAKEN
    return Result.EMAIL_TAKEN


def _login(
    db: Session, request: Request, payload: api.Command, response: Response
) -> bytes:
    name, password, _ = payload.values
    row = storage.select_np_accounts_login(db, {"name": name}).first()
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
    storage.delete_np_sessions(db)
    inserted = storage.insert_np_sessions(db, params)
    if not inserted:
        return bytes([Result.ONLINE])
    storage.update_np_accounts(db, params)
    account = (
        string(row.online_name)
        + string(row.avatar_url)
        + struct.pack("<q", row.user_id)
    )
    contacts = presence(db, row.user_id, row.npid, True, response)
    response.close = False
    return b"\0" + account + contacts


def _discover(db: Session, command: int, payload: api.Command) -> bytes:
    com_id = payload.communication_id
    if not com_id:
        return bytes([Result.INVALID_INPUT])
    target = payload.target
    if target == 0:
        return bytes([Result.INVALID_INPUT])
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
        prefix, integer = "H", "H"
    else:
        ids = storage.select_np_worlds_discover(db, {"id": com_id, "srv": target}).all()
        prefix, integer = "I", "I"
    if not ids:
        storage.insert_np_worlds_discover(db, {"id": com_id, "srv": target or 1})
        ids = [1]
    return struct.pack(f"<x{prefix}{len(ids)}{integer}", len(ids), *ids)


def _udp(db: Session, request: fnt.RequestBase) -> Response:
    if request.command.uid is None or not request.client_port:
        return Response()
    try:
        ip = IPv4Address(request.client_ip)
    except ValueError:
        return Response()
    uid = request.command.uid
    # The legacy 9-byte probe has no authenticator. Require the TCP peer IP.
    valid = storage.update_np_sessions(
        db, {"uid": uid, "port": request.client_port, "ip": str(ip)}
    )
    return (
        Response(body=struct.pack(">xx4sH", ip.packed, request.client_port))
        if valid
        else Response()
    )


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

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        out = api.Reply(close=True)
        try:
            with db.begin_nested():
                user = storage.update_np_sessions_command(
                    db, {"cid": request.connection_id}
                ).first()
                if (user is None) != self.anonymous:
                    out.payload = bytes([Result.INVALID])
                    out.close = user is None
                    return out
                out.close = user is None
                if request.command.malformed:
                    raise ValueError("Malformed NP request")
                out.payload = self.execute(db, request, user, request.command, out)
            return out
        except (ValueError, SQLAlchemyError) as exc:
            result = (
                Result.MALFORMED
                if isinstance(exc, ValueError)
                else Result.STORAGE_ERROR
            )
            return api.Reply(payload=bytes([result]), close=True)

    anonymous = False

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        raise NotImplementedError


class ConnectHandler(ServiceHandler):
    _request: req.ConnectRequest
    _result: api.ConnectResult
    response: res.ConnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        return Response()


class DisconnectHandler(ServiceHandler):
    _request: req.DisconnectRequest
    _result: api.DisconnectResult
    response: res.DisconnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        return logout(db, request.connection_id)


class KeepAliveHandler(ServiceHandler):
    _request: req.KeepAliveRequest
    _result: api.KeepAliveResult
    response: res.KeepAliveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        storage.update_np_sessions_handle(db, {"cid": request.connection_id})
        return Response()


class BindAddressHandler(ServiceHandler):
    _request: req.BindAddressRequest
    _result: api.BindAddressResult
    response: res.BindAddressResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        return _udp(db, request)


class LogoutHandler(ServiceHandler):
    _request: req.LogoutRequest
    _result: api.LogoutResult
    response: res.LogoutResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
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
        payload: api.Command,
        out: Response,
    ) -> bytes:
        return _login(db, request, payload, out)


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
        payload: api.Command,
        out: Response,
    ) -> bytes:
        return bytes([_create(db, payload)])


class AddFriendHandler(ServiceHandler):
    _request: req.AddFriendRequest
    _result: api.AddFriendResult
    response: res.AddFriendResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        return change(db, user.user_id, user.npid, 4, payload.values[0], out)


class RemoveFriendHandler(ServiceHandler):
    _request: req.RemoveFriendRequest
    _result: api.RemoveFriendResult
    response: res.RemoveFriendResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        return change(db, user.user_id, user.npid, 5, payload.values[0], out)


class BlockUserHandler(ServiceHandler):
    _request: req.BlockUserRequest
    _result: api.BlockUserResult
    response: res.BlockUserResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        return change(db, user.user_id, user.npid, 6, payload.values[0], out)


class UnblockUserHandler(ServiceHandler):
    _request: req.UnblockUserRequest
    _result: api.UnblockUserResult
    response: res.UnblockUserResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        return change(db, user.user_id, user.npid, 7, payload.values[0], out)


class ListServersHandler(ServiceHandler):
    _request: req.ListServersRequest
    _result: api.ListServersResult
    response: res.ListServersResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        return _discover(db, 8, payload)


class ListWorldsHandler(ServiceHandler):
    _request: req.ListWorldsRequest
    _result: api.ListWorldsResult
    response: res.ListWorldsResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        return _discover(db, 9, payload)


class GetPeerAddressHandler(ServiceHandler):
    _request: req.GetPeerAddressRequest
    _result: api.GetPeerAddressResult
    response: res.GetPeerAddressResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        name = payload.values[0]
        if len(name.encode()) > 16:
            raise ValueError("Name too long")
        target = storage.select_np_sessions(
            db, {"name": name, "uid": user.user_id}
        ).first()
        if not target:
            return bytes([Result.NOT_FOUND])
        address = IPv4Address(target.addr).packed if target.udp_port else bytes(4)
        return struct.pack("<x4sH", address, target.udp_port)


class GetTicketHandler(ServiceHandler):
    _request: req.GetTicketRequest
    _result: api.GetTicketResult
    response: res.GetTicketResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        serial = storage.select_command(db)
        try:
            blob = ticket(
                user.user_id, user.npid, payload.service, payload.cookie, serial
            )
            if len(blob) > MAX_PAYLOAD - 5:
                raise ValueError("Ticket too large")
        except (ValueError, struct.error):
            out.close = True
            return bytes([Result.INVALID_INPUT])
        return struct.pack("<xI", len(blob)) + blob


class UnsupportedHandler(ServiceHandler):
    _request: req.UnsupportedRequest
    _result: api.UnsupportedResult
    response: res.UnsupportedResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        return bytes([Result.UNSUPPORTED])


class InvalidHandler(ServiceHandler):
    _request: req.InvalidRequest
    _result: api.InvalidResult
    response: res.InvalidResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        user,
        payload: api.Command,
        out: Response,
    ) -> bytes:
        out.close = True
        return bytes([Result.INVALID])
