import secrets
from core.settings import runtime_options
from frontends.relay.allocation import post_allocation
from core.contracts.relay import CreateRelay
from frontends.gamespy.library.title_keys import TITLE_KEYS
from frontends.gamespy.library.encryption.gs_encryption import ChatCrypt

from ..abstractions.contracts import (
    IrcParam,
    RequestBase,
)
from ..abstractions.handler import (
    ChannelHandlerBase,
    ChannelMessageHandlerBase,
    CmdHandlerBase,
    PostLoginHandlerBase,
)
from ..aggregates.enums import (
    CommandName,
    MessageType,
    ModeRequestType,
)
from ..aggregates.exceptions import (
    LoginFailedException,
    NoUniqueNickException,
    UserNotInChannelException,
)
from ..contracts.requests import (
    usable_nickname,
    AtmRequest,
    CdkeyRequest,
    ControlRequest,
    CryptRequest,
    GetCKeyRequest,
    GetChannelKeyRequest,
    GetKeyRequest,
    GetUdpRelayRequest,
    InviteRequest,
    JoinRequest,
    KickRequest,
    ListRequest,
    LoginPreAuthRequest,
    LoginRequest,
    ModeRequest,
    NamesRequest,
    NickRequest,
    NoticeRequest,
    PartRequest,
    PingRequest,
    PrivateRequest,
    QuitRequest,
    SetCKeyRequest,
    SetChannelKeyRequest,
    SetKeyRequest,
    TopicRequest,
    UserIPRequest,
    UserRequest,
    UtmRequest,
    WhoIsRequest,
    WhoRequest,
)
from ..contracts.responses import (
    AtmResponse,
    CdKeyResponse,
    ControlResponse,
    CryptResponse,
    GetCKeyResponse,
    GetChannelKeyResponse,
    GetKeyResponse,
    JoinResponse,
    KickResponse,
    ListResponse,
    LoginResponse,
    ModeResponse,
    NamesResponse,
    NickResponse,
    NoticeResponse,
    PartResponse,
    PingResponse,
    PrivateResponse,
    SetCKeyResponse,
    SetChannelKeyResponse,
    TopicResponse,
    UserIPResponse,
    UtmResponse,
    WhoIsResponse,
    WhoResponse,
)
from ..contracts.results import (
    AtmResult,
    CdKeyResult,
    ControlResult,
    CryptResult,
    GetCKeyResult,
    GetChannelKeyResult,
    GetKeyResult,
    InvitationResult,
    JoinResult,
    KickResult,
    ListResult,
    LoginResult,
    ModeResult,
    NamesResult,
    NickResult,
    NoticeResult,
    PartResult,
    PingResult,
    PrivateResult,
    SetCKeyResult,
    SetChannelKeyResult,
    TopicResult,
    UserIPResult,
    UtmResult,
    WhoIsResult,
    WhoResult,
)
from .client import Client

# region General


class CdKeyHandler(CmdHandlerBase):
    _request: CdkeyRequest

    def __init__(self, client: Client, request: CdkeyRequest):
        assert isinstance(request, CdkeyRequest)
        super().__init__(client, request)

    def _response_construct(self) -> None:
        self._response = CdKeyResponse(CdKeyResult())


class CryptHandler(CmdHandlerBase):
    _request: CryptRequest
    _result: CryptResult

    def __init__(self, client: Client, request: RequestBase):
        assert isinstance(request, CryptRequest)
        super().__init__(client, request)
        self._result_cls = CryptResult

    def _data_operate(self) -> None:
        from core.contracts.chat.exceptions import ChatException

        key = TITLE_KEYS.get(self._request.gamename)
        if not key:
            raise ChatException("Unknown game compatibility key")
        self._title_key = key
        super()._data_operate()
        self._client.info.gamename = self._request.gamename

    def _response_construct(self) -> None:
        self._response = CryptResponse(self._result)

    def _response_send(self) -> None:
        super()._response_send()
        self._client.crypto = ChatCrypt(self._title_key)


class GetKeyHandler(CmdHandlerBase):
    _request: GetKeyRequest
    _result: GetKeyResult
    _response: GetKeyResponse

    def __init__(self, client: Client, request: GetKeyRequest):
        assert isinstance(request, GetKeyRequest)
        super().__init__(client, request)


from core.contracts.chat.results import RelayResult

from ..contracts.responses import InvitationResponse, RelayResponse


def _reserve_login(handler, error_type):
    candidate = handler._result
    if not usable_nickname(candidate.account_name):
        raise error_type("No usable nickname")
    # Reuse the prepared grant. The server rechecks the identity before reservation.
    handler._temp_data["data"]["reservation"] = [
        candidate.profile_id,
        candidate.account_name,
    ]
    handler._upload_data()
    handler._fetch_data()
    handler._client.info.login_profile_id = handler._result.profile_id


class LoginPreAuthHandler(CmdHandlerBase):
    _request: LoginPreAuthRequest
    _result: LoginResult
    _response: LoginResponse

    def _data_operate(self) -> None:
        self._request.game_name = self._client.info.gamename or ""
        super()._data_operate()
        _reserve_login(self, LoginFailedException)


class GetUdpRelayHandler(CmdHandlerBase):
    _result: RelayResult
    _response: RelayResponse
    _request: GetUdpRelayRequest

    def _prepare_data(self):
        super()._prepare_data()
        data = self._temp_data["data"]
        data["remote_relay"] = bool(runtime_options.get("UNISPY_URS_API_URL"))
        if not data["remote_relay"]:
            data["relay_key"] = 1 + secrets.randbelow(2147483646)

    def __init__(self, client: Client, request: GetUdpRelayRequest):
        assert isinstance(request, GetUdpRelayRequest)
        super().__init__(client, request)

    def _data_operate(self) -> None:
        super()._data_operate()
        if self._result.remote_relay:
            route = post_allocation(
                CreateRelay(
                    kind="peerchat",
                    label=f"peerchat:{self._result.channel}",
                    reuse_label=True,
                )
            )
            self._result.allocation = " ".join(map(str, route)) if route else None


class InviteHandler(CmdHandlerBase):
    _request: InviteRequest

    def __init__(self, client: Client, request: InviteRequest):
        assert isinstance(request, InviteRequest)
        super().__init__(client, request)

    def _response_construct(self) -> None:
        info = self._client.info
        for peer in list(Client.pool.values()):
            if peer.info.nick_name == self._request.nick_name:
                peer.send(
                    InvitationResponse(
                        InvitationResult(
                            prefix=info.irc_prefix,
                            nick=self._request.nick_name,
                            channel=self._request.channel_name,
                        )
                    )
                )
                break


class ListHandler(PostLoginHandlerBase):
    _request: ListRequest
    _result: ListResult
    _response: ListResponse

    def __init__(self, client: Client, request: ListRequest):
        assert isinstance(request, ListRequest)
        super().__init__(client, request)


class LoginHandler(CmdHandlerBase):
    _request: LoginRequest
    _result: LoginResult
    _response: LoginResponse

    def __init__(self, client: Client, request: LoginRequest):
        assert isinstance(request, LoginRequest)
        super().__init__(client, request)

    def _data_operate(self) -> None:
        super()._data_operate()
        _reserve_login(self, NoUniqueNickException)


class NickHandler(CmdHandlerBase):
    _request: NickRequest
    _result: NickResult
    _response: NickResponse

    def __init__(self, client: Client, request: NickRequest):
        assert isinstance(request, NickRequest)
        super().__init__(client, request)

    def _request_check(self) -> None:
        if (
            self._request.nick_name is None
            and self._client.info.login_profile_id is None
        ):
            raise NoUniqueNickException("Login required for NICK *")

    def _data_operate(self) -> None:
        super()._data_operate()
        self._client.info.nick_name = self._result.nick_name


class PingHandler(CmdHandlerBase):
    _request: PingRequest
    _result: PingResult
    _response: PingResponse

    def __init__(self, client: Client, request: PingRequest):
        assert isinstance(request, PingRequest)
        super().__init__(client, request)


class QuitHandler(CmdHandlerBase):
    _request: QuitRequest

    def __init__(self, client: Client, request: QuitRequest):
        assert isinstance(request, QuitRequest)
        super().__init__(client, request)

    def _data_operate(self) -> None:
        # PART requires a registered sender. QUIT deletes their cache entry.
        for channel_name in tuple(self._client.info.joined_channels):
            req = PartRequest(
                command_name=CommandName.PART,
                raw_request="",
                irc=IrcParam(prefix="", command="", params=[], trailing=""),
                channel_name=channel_name,
                reason=self._request.reason,
            )
            handler = PartHandler(self._client, req, acknowledge=False)
            handler.handle()
            self._client.leave_channel(channel_name)
        super()._data_operate()


class SetKeyHandler(PostLoginHandlerBase):
    _request: SetKeyRequest

    def __init__(self, client: Client, request: SetKeyRequest):
        assert isinstance(request, SetKeyRequest)
        super().__init__(client, request)


class UserHandler(CmdHandlerBase):
    _request: UserRequest

    def __init__(self, client: Client, request: UserRequest):
        assert isinstance(request, UserRequest)
        super().__init__(client, request)

    def _data_operate(self) -> None:
        super()._data_operate()
        self._client.info.user_name = self._request.user_name


class UserIPHandler(CmdHandlerBase):
    _request: UserIPRequest
    _response: UserIPResponse

    def __init__(self, client: Client, request: UserIPRequest):
        assert isinstance(request, UserIPRequest)
        super().__init__(client, request)

    def _data_operate(self) -> None:
        super()._data_operate()
        self._result = UserIPResult(remote_ip=self._client.connection.remote_ip)


class WhoHandler(CmdHandlerBase):
    _request: WhoRequest
    _result: WhoResult
    _response: WhoResponse

    def __init__(self, client: Client, request: WhoRequest):
        assert isinstance(request, WhoRequest)
        super().__init__(client, request)


class WhoIsHandler(CmdHandlerBase):
    _request: WhoIsRequest
    _result: WhoIsResult
    _response: WhoIsResponse

    def __init__(self, client: Client, request: WhoIsRequest):
        assert isinstance(request, WhoIsRequest)
        super().__init__(client, request)


# region channel


class GetChannelKeyHandler(ChannelHandlerBase):
    _request: GetChannelKeyRequest
    _result: GetChannelKeyResult
    _response: GetChannelKeyResponse

    def __init__(self, client: Client, request: GetChannelKeyRequest):
        assert isinstance(request, GetChannelKeyRequest)
        super().__init__(client, request)
        self._is_broadcast = True


class GetCKeyHandler(ChannelHandlerBase):
    _request: GetCKeyRequest
    _result: GetCKeyResult
    _response: GetCKeyResponse

    def __init__(self, client: Client, request: GetCKeyRequest):
        assert isinstance(request, GetCKeyRequest)
        super().__init__(client, request)


class JoinHandler(ChannelHandlerBase):
    _request: JoinRequest
    _result: JoinResult
    _response: JoinResponse

    def __init__(self, client: Client, request: JoinRequest):
        assert isinstance(request, JoinRequest)
        request.profile_id = client.info.login_profile_id
        super().__init__(client, request)
        self._is_except_sender = True
        self._is_broadcast = True

    def _response_send(self) -> None:
        super()._response_send()
        # join request need send back to joiner
        self._client.send(self._response)
        # irc protocol join require ciNameReplyHandler
        self._client.join_channel(self._result.channel_name)
        names_req = NamesRequest(
            command_name=CommandName.NAMES,
            raw_request="",
            irc=IrcParam(prefix="", command="", params=[], trailing=""),
            channel_name=self._result.channel_name,
        )
        names_handler = NamesHandler(self._client, names_req)
        names_handler.handle()


class KickHandler(ChannelHandlerBase):
    _request: KickRequest
    _result: KickResult
    _response: KickResponse

    def __init__(self, client: Client, request: KickRequest):
        assert isinstance(request, KickRequest)
        super().__init__(client, request)

    def _response_send(self) -> None:
        Client.notify_kick(self._result, {self._client.server_config.server_id})

    def _handle_exception(self, ex: Exception) -> None:
        if isinstance(ex, UserNotInChannelException):
            ex.target_nick = self._request.kickee_nick_name
        super()._handle_exception(ex)


class ModeHandler(ChannelHandlerBase):
    _request: ModeRequest
    _result: ModeResult
    _response: ModeResponse

    def __init__(self, client: Client, request: ModeRequest):
        assert isinstance(request, ModeRequest)
        super().__init__(client, request)

    def _prepare_data(self):
        super()._prepare_data()
        self._temp_data["data"] = self._request.model_dump(
            mode="json", include={"channel_name", "changes"}
        )
        from frontends.library.passwords import enroll
        from core.contracts.chat.enums import ChannelMode

        for change, entry in zip(
            self._request.changes, self._temp_data["data"]["changes"]
        ):
            if change.mode == ChannelMode.PASSWORD_PROTECTED and isinstance(
                change.value, str
            ):
                entry["value"], entry["grant_envelope"] = enroll(
                    "chat", change.value.encode()
                )

    def _request_check(self) -> None:
        super()._request_check()
        self._is_fetching = not self._request.changes

    def _response_construct(self):
        if self._request.request_type == ModeRequestType.GET_CHANNEL_MODES:
            super()._response_construct()


class NamesHandler(ChannelHandlerBase):
    _request: NamesRequest
    _result: NamesResult
    _response: NamesResponse

    def __init__(self, client: Client, request: NamesRequest):
        assert isinstance(request, NamesRequest)
        super().__init__(client, request)


class PartHandler(ChannelHandlerBase):
    _request: PartRequest
    _result: PartResult
    _response: PartResponse

    def __init__(
        self, client: Client, request: PartRequest, *, acknowledge: bool = True
    ):
        assert isinstance(request, PartRequest)
        self._acknowledge = acknowledge
        super().__init__(client, request)
        self._is_except_sender = True
        self._is_broadcast = True

    def _response_send(self) -> None:
        self._client.leave_channel(self._result.channel_name)
        super()._response_send()
        if self._acknowledge:
            self._client.send(self._response)


class SetChannelKeyHandler(ChannelHandlerBase):
    _request: SetChannelKeyRequest
    _result: SetChannelKeyResult
    _response: SetChannelKeyResponse

    def __init__(self, client: Client, request: SetChannelKeyRequest):
        assert isinstance(request, SetChannelKeyRequest)
        super().__init__(client, request)
        self._is_broadcast = True


class SetCKeyHandler(ChannelHandlerBase):
    _request: SetCKeyRequest
    _result: SetCKeyResult
    _response: SetCKeyResponse

    def __init__(self, client: Client, request: SetCKeyRequest):
        assert isinstance(request, SetCKeyRequest)
        super().__init__(client, request)


class TopicHandler(ChannelHandlerBase):
    _request: TopicRequest
    _result: TopicResult
    _response: TopicResponse

    def __init__(self, client: Client, request: TopicRequest):
        assert isinstance(request, TopicRequest)
        super().__init__(client, request)
        self._is_broadcast = True


# region Message


class ATMHandler(ChannelMessageHandlerBase):
    _request: AtmRequest
    _result: AtmResult
    _response: AtmResponse

    def __init__(self, client: Client, request: AtmRequest):
        assert isinstance(request, AtmRequest)
        super().__init__(client, request)


class UTMHandler(ChannelMessageHandlerBase):
    _request: UtmRequest
    _result: UtmResult
    _response: UtmResponse

    def __init__(self, client: Client, request: UtmRequest):
        assert isinstance(request, UtmRequest)
        super().__init__(client, request)


class NoticeHandler(ChannelMessageHandlerBase):
    _request: NoticeRequest
    _result: NoticeResult
    _response: NoticeResponse

    def __init__(self, client: Client, request: NoticeRequest):
        assert isinstance(request, NoticeRequest)
        super().__init__(client, request)


class PrivateHandler(ChannelMessageHandlerBase):
    _request: PrivateRequest
    _result: PrivateResult
    _response: PrivateResponse

    def __init__(self, client: Client, request: PrivateRequest):
        assert isinstance(request, PrivateRequest)
        super().__init__(client, request)

    def _response_send(self) -> None:
        # User messages are delivered directly by the backend after commit.
        if self._request.type != MessageType.USER_MESSAGE:
            super()._response_send()


class ControlHandler(CmdHandlerBase):
    _request: ControlRequest
    _result: ControlResult
    _response: ControlResponse

    def _data_operate(self):
        from core.contracts.chat.results import ControlReply

        req = self._request
        assert req.command_name is not None
        cmd = req.command_name.value
        args = list(req.irc.params)
        if req.irc.trailing:
            args.append(req.irc.trailing)
        required = {
            "LUSERS": 0,
            "USERHOST": 0,
            "OPER": 3,
            "REGISTERNICK": 2,
            "SETGROUP": 2,
            "KILL": 2,
        }
        nick = self._client.info.nick_name or "*"
        if len(args) < required.get(cmd, 1):
            self._result = ControlResult(
                replies=[
                    ControlReply(recipient=nick, outcome="incomplete", subject=cmd)
                ]
            )
            return
        req.target = args[0] if args else ""
        if cmd == "REGISTERNICK":
            ns, name = args[:2]
            if not (
                ns.isascii()
                and ns.isdigit()
                and int(ns) <= 2147483647
                and name
                and name != "*"
                and not any(c.isspace() or c in "\\:" for c in name)
            ):
                self._result = ControlResult(
                    replies=[
                        ControlReply(
                            recipient=nick,
                            outcome="registration_failed"
                            if self._client.info.login_profile_id
                            else "unregistered",
                        )
                    ]
                )
                return
            req.namespace, req.target = int(ns), name
        elif cmd == "SETGROUP":
            req.group_name = args[1]
        elif cmd == "KILL":
            req.reason = args[1]
        elif cmd.startswith("DEL"):
            req.policy_id = int(req.target) if req.target.isdecimal() else None
        elif cmd == "OPER":
            self._client.info.operator_id = None
            req.email = args[1]
        super()._data_operate()

    def _prepare_data(self):
        super()._prepare_data()
        info = self._client.info
        data = self._temp_data["data"]
        data.pop("command_name", None)
        irc = data.pop("irc")
        data.pop("raw_request", None)
        if self._request.command_name == CommandName.OPER:
            from frontends.verification.accounts import account

            args = irc["params"]
            secret = args[2] if len(args) >= 3 else irc["trailing"]
            data["grant"] = account(
                self._temp_data["info"], secret, email=data["email"]
            )
        data.update(profile_id=info.login_profile_id, operator_id=info.operator_id)

    def _response_construct(self):
        result = self._result
        if result.operator_id:
            self._client.info.operator_id = result.operator_id
        if result.registered_nick:
            self._client.info.uniquenick = result.registered_nick
        if result.kill_event:
            self._client.websocket_message_callback(result.kill_event)
        if result.replies:
            super()._response_construct()
