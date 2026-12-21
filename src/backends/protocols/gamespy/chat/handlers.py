from datetime import datetime
from typing import TYPE_CHECKING, cast
from uuid import UUID

from backends.services import client_sessions as shared
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import backends.library.abstractions.handler_base as hb
from backends.library.abstractions.contracts import OKResponse
from backends.library.database.engine import get_engine
from backends.library.database.pg_orm import (
    ChatChannelCaches,
    ChatChannelUserCaches,
    ChatUserCaches,
)
from backends.protocols.gamespy import partner
from backends.services.chat.service import ChatService, JoinDenied
from backends.services.relay.allocation import resolve_channel_relay
from core.contracts.chat.enums import (
    ChannelMemberMode,
    ChannelMemberRole,
    GetKeyRequestType,
    LoginRequestType,
    MessageType,
    TopicRequestType,
)
from core.contracts.chat.exceptions import (
    BannedFromChanException,
    ChannelIsFullException,
    ChannelOperatorRequiredException,
    ChatException,
    InviteOnlyChanException,
    LoginFailedException,
    NickNameInUseException,
    NoSuchChannelException,
    NoSuchNickException,
    NotRegisteredException,
    NoUniqueNickException,
    UserNotInChannelException,
)
from core.contracts.chat.messages import (
    KickNotification,
    KillNotification,
    PrivateNotification,
    WebsocketMessage,
    chat_event,
)
from core.contracts.chat.results import (
    AtmResult,
    CryptResult,
    GetChannelKeyResult,
    GetCKeyResult,
    GetKeyResult,
    JoinResult,
    KickResult,
    ListResult,
    LoginResult,
    ModeResult,
    NamesResult,
    NamesResultData,
    NickResult,
    NoticeResult,
    PartResult,
    PingResult,
    PrivateResult,
    RelayResult,
    SetChannelKeyResult,
    SetCKeyResult,
    TopicResult,
    UtmResult,
    WhoIsResult,
    WhoResult,
)
from core.log_manager import GLOBAL_LOGGER

from . import data, routing
from .brocker import get_brocker, get_manager
from .helper import ChannelHelper, PeerChatMembership, channel_policy
from .policy import policies
from .requests import (
    AtmRequest,
    CdkeyRequest,
    ChannelRequestBase,
    CryptRequest,
    GetChannelKeyRequest,
    GetCKeyRequest,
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
    RequestBase,
    SetChannelKeyRequest,
    SetCKeyRequest,
    SetKeyRequest,
    TopicRequest,
    UserRequest,
    UtmRequest,
    WhoIsRequest,
    WhoRequest,
)
from .responses import (
    AtmResponse,
    CryptResponse,
    GetChannelKeyResponse,
    GetCKeyResponse,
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
    RelayResponse,
    SetChannelKeyResponse,
    SetCKeyResponse,
    TopicResponse,
    UtmResponse,
    WhoIsResponse,
    WhoResponse,
)

# abstraction


class HandlerBase(hb.HandlerBase):
    _request: RequestBase
    _user: ChatUserCaches | None
    _session: Session

    def __init__(self, request: RequestBase) -> None:
        super().__init__(request)
        self._user = None

    def _request_check(self) -> None:
        self._get_user()
        self._check_user()
        data.flush_changes(self._session)

    def _require_registered_user(self) -> ChatUserCaches:
        self._get_user()
        if (
            not self._user
            or not self._user.nick_name
            or self._user.nick_name == self._request.info.ip_addr
            or not self._user.user_name
        ):
            raise NotRegisteredException("You have not registered")
        self._check_user()
        return self._user

    def _get_user(self):
        self._user = data.get_user_cache_by_ip(
            self._request.info.server_id,
            self._request.info.client_ip,
            self._request.info.client_port,
            self._session,
        )

    def _check_user(self):
        state = shared.current.get()
        if state and state.get("hosted") and self._user is not None:
            shared.require_user()
        if self._user is None:
            raise NoSuchNickException(
                f"Can not find user with ip: {self._request.info.ip_addr} server id: {self._request.info.server_id}"
            )
        self._user.update_time = datetime.now()  # type: ignore


class ChannelHandlerBase(HandlerBase):
    _request: ChannelRequestBase
    _channel: ChatChannelCaches | None
    _channel_user: ChatChannelUserCaches | None

    def __init__(self, request: RequestBase) -> None:
        super().__init__(request)
        self._channel = None
        self._channel_user = None

    def _request_check(self) -> None:
        self._get_user()
        self._check_user()

        self._get_channel()
        self._check_channel()

        self._get_channel_user()
        self._check_channel_user()
        data.flush_changes(self._session)

    def _get_channel(self):
        self._channel = data.get_channel_by_name(
            self._request.data.channel_name, self._session
        )

    def _get_channel_user(self):
        assert self._user is not None
        # typechecking require this step
        nick = self._user.nick_name
        assert isinstance(nick, str)
        self._channel_user = data.get_channel_user_cache_by_nick_name(
            self._request.data.channel_name,
            nick,
            self._session,
        )

    def _check_channel(self):
        if self._channel is None:
            raise NoSuchChannelException(
                f"Can not find channel with name: {self._request.data.channel_name}",
                self._request.data.channel_name,
            )
        self._channel.update_time = datetime.now()

    def _check_channel_user(self):
        if self._channel_user is None:
            raise NoSuchNickException(
                f"Can not find channel user with channel name: {self._request.data.channel_name}, ip address: {self._request.info.ip_addr}"
            )
        self._channel_user.update_time = datetime.now()


class MessageHandlerBase(ChannelHandlerBase):
    def __init__(self, request: RequestBase) -> None:
        super().__init__(request)


# region General


class PingHandler(HandlerBase):
    _request: PingRequest
    _result: PingResult
    response: PingResponse

    def _result_construct(self) -> None:
        assert self._user is not None
        assert isinstance(self._user.nick_name, str)
        assert isinstance(self._user.user_name, str)
        self._result = PingResult(
            nick_name=self._user.nick_name, user_name=self._user.user_name
        )


class CdKeyHandler(HandlerBase):
    _request: CdkeyRequest
    _result: None
    response: OKResponse

    def _data_operate(self) -> None:
        is_valid = data.is_cdkey_valid(self._request.data.cdkey, self._session)
        if not is_valid:
            raise LoginFailedException("cdkey not matched")


class CryptHandler(HandlerBase):
    _request: CryptRequest
    _result: CryptResult
    response: CryptResponse

    def _request_check(self) -> None:
        pass

    def _data_operate(self) -> None:
        if not data.game_exists(self._request.data.gamename, self._session):
            raise ChatException("Unknown game")

    def _result_construct(self) -> None:
        self._result = CryptResult()


class GetKeyHandler(HandlerBase):
    _request: GetKeyRequest
    _result: GetKeyResult
    response: GetKeyResponse

    def _data_operate(self) -> None:
        caches = data.get_user_cache_by_nick_name(
            self._request.data.nick_name, self._session
        )

        if caches is None:
            raise NoSuchNickException("nick not found")
        if TYPE_CHECKING:
            kv = cast(dict, caches.key_value)
            self._values = cast(list, kv.keys())

    def _result_construct(self) -> None:
        self._result = GetKeyResult(
            nick_name=self._request.data.nick_name,
            values=self._values,
            cookie=self._request.data.cookie,
        )


class GetUdpRelayHandler(HandlerBase):
    _request: GetUdpRelayRequest
    _result: RelayResult
    response: RelayResponse

    def _data_operate(self) -> None:
        info = self._request.info
        channel = self._request.data.channel_name
        member = data.get_channel_user_cache_by_name_and_ip_port(
            channel, info.client_ip, info.client_port, self._session
        )
        if (
            not self._user
            or not self._user.nick_name
            or not member
            or member.server_id != info.server_id
            or member.nick_name != self._user.nick_name
        ):
            raise NoSuchChannelException("Channel membership required", channel)
        result = RelayResult(channel=channel, nick=self._user.nick_name)
        self._result = result
        if self._request.data.remote_relay:
            result.remote_relay = True
            return
        if not self._request.data.relay_key:
            return
        allocation = resolve_channel_relay(
            self._request.data.relay_key, channel, self._session
        )
        if allocation:
            result.allocation = allocation


class InviteHandler(HandlerBase):
    _request: InviteRequest
    _result: None
    response: OKResponse

    def _data_operate(self) -> None:
        chann = data.get_channel_by_name_and_ip_port(
            self._request.data.channel_name,
            self._request.info.client_ip,
            self._request.info.client_port,
            self._session,
        )
        if chann is None or not self._user or not self._user.nick_name:
            raise NoSuchChannelException(
                "you have to be in this channel to invite your friends",
                self._request.data.channel_name,
            )

        member = data.get_channel_user_cache_by_name_and_ip_port(
            chann.channel_name,
            self._request.info.client_ip,
            self._request.info.client_port,
            self._session,
        )
        if (
            not member
            or member.nick_name != self._user.nick_name
            or member.server_id != self._request.info.server_id
        ):
            raise NoSuchChannelException("Membership required", chann.channel_name)
        nick = self._request.data.nick_name
        if data.get_user_cache_by_nick_name(nick, self._session) is None:
            raise NoSuchNickException("Invite target is offline")
        if nick not in (chann.invitations or []):
            chann.invitations = [*(chann.invitations or []), nick]


class ListHandler(HandlerBase):
    _request: ListRequest
    _result: ListResult
    response: ListResponse

    def _request_check(self) -> None:
        self._require_registered_user()

    def _data_operate(self) -> None:
        assert self._user and self._user.nick_name and self._user.user_name
        self._result = ListResult(
            invoker_nick_name=self._user.nick_name,
            invoker_user_name=self._user.user_name,
            channel_info_list=data.list_channels(
                self._request.data, self._user, self._session
            ),
        )


class LoginPreAuthHandler(HandlerBase):
    _request: LoginPreAuthRequest
    _result: LoginResult
    response: LoginResponse

    def _request_check(self) -> None:
        self._get_user()
        if self._user is not None:
            raise LoginFailedException("Already registered")

    def _data_operate(self) -> None:

        from backends.protocols.gamespy.presence_connection_manager.tickets import (
            resolve,
        )

        req = self._request.data
        if req.auth_kind == "gp_ticket":
            profile_id = (
                shared.gamespy_profile(self._session)
                if shared.active()
                else resolve(req.auth_token, self._session)
            )
            if profile_id is None:
                raise LoginFailedException("Expired GP login ticket")
            from backends.services.client_sessions import attach

            attach(self._session, profile_id)
            # Preserve the GP ticket flow for clients already authenticated by GP.
            profile = data.active_profile(self._session, profile_id)
            if (
                not profile
                or (not shared.active() and not req.partner_challenge)
                or not partner.allows_title(self._session, profile.id, req.game_name)
            ):
                raise LoginFailedException("Invalid login")
            name = profile.nick
        else:
            account = partner.with_grant(
                self._session, req.auth_token, req.partner_challenge, req.game_name
            )
            if account is None:
                raise LoginFailedException("Invalid login")
            _, profile, sub = account
            shared.opened(self._session, profile.id, account=profile.user_id)
            name = sub.unique_nick or profile.nick
        if not name:
            raise LoginFailedException("No account nickname")
        self._result = LoginResult(
            profile_id=profile.id, user_id=profile.user_id, account_name=name
        )
        if req.reservation is None:
            return
        if req.reservation != (profile.id, name):
            raise LoginFailedException("Login identity changed")
        info = self._request.info
        self._user = ChatUserCaches(
            server_id=info.server_id,
            remote_ip=info.client_ip,
            remote_port=info.client_port,
            nick_name=name,
            user_name=None,
            game_name=req.game_name,
            update_time=datetime.now(),
        )
        data.stage_user(self._session, self._user)
        data.flush_nick(self._session, "*", name)


class LoginHandler(HandlerBase):
    _request: LoginRequest
    _result: LoginResult
    response: LoginResponse

    def _request_check(self) -> None:
        # LOGIN precedes USER. There is normally no cache entry yet.
        data.clean_expired_user_cache(self._session)
        self._get_user()
        if self._user is not None:
            raise LoginFailedException("Already registered")

    def _data_operate(self) -> None:
        req = self._request.data
        info = self._request.info
        by_unique = req.request_type == LoginRequestType.UNIQUE_NICK_LOGIN
        user_id, profile_id, name = data.resolve_chat_login(
            namespace_id=req.namespace_id,
            password_hash=req.password_hash,
            unique_nick=req.unique_nick if by_unique else None,
            nick=None if by_unique else req.nick_name,
            email=None if by_unique else req.email,
            session=self._session,
            use_profile_name=req.use_profile_name,
        )
        shared.opened(self._session, profile_id, account=user_id)
        self._result = LoginResult(
            profile_id=profile_id, user_id=user_id, account_name=name
        )
        if req.reservation is None:
            return
        if req.reservation != (profile_id, name):
            raise LoginFailedException("Login identity changed")
        self._user = ChatUserCaches(
            server_id=info.server_id,
            remote_ip=info.client_ip,
            remote_port=info.client_port,
            nick_name=name,
            user_name=None,
            game_name="",
            update_time=datetime.now(),
        )
        data.stage_user(self._session, self._user)
        data.flush_nick(self._session, "*", name)


class NickHandler(HandlerBase):
    _request: NickRequest
    _result: NickResult
    response: NickResponse

    def _data_operate(self) -> None:
        assert self._user is not None
        old = self._user.nick_name
        name = self._request.data.nick_name
        if name is None:
            if not old or old == self._request.info.ip_addr:
                raise NoUniqueNickException("Login required for existing nickname")
            return
        self._user.nick_name = name
        data.flush_nick(self._session, old or "*", name)

    def _result_construct(self) -> None:
        assert self._user is not None and self._user.nick_name
        self._result = NickResult(nick_name=self._user.nick_name)


class QuitHandler(HandlerBase):
    _request: QuitRequest
    _result: None
    response: OKResponse

    def _request_check(self) -> None:
        # A failed LOGIN can disconnect before it owns a cache entry.
        self._get_user()

    def _data_operate(self) -> None:
        if self._user is None:
            return
        state = shared.current.get()
        if state and state.get("hosted"):
            shared.require_user()
            shared.logout(self._session)
        data.remove_user_cache_by_ip(
            self._request.info.server_id,
            self._request.info.client_ip,
            self._request.info.client_port,
            self._session,
        )
        data.db_flush(self._session)


class SetKeyHandler(HandlerBase):
    _request: SetKeyRequest
    _result: None
    response: OKResponse

    def _data_operate(self) -> None:
        assert self._user
        assert self._user.nick_name
        user = data.get_user_cache_by_nick_name(self._user.nick_name, self._session)
        if user is None:
            raise NoSuchNickException("The ip and port is not find in database")

        user.key_value = self._request.data.key_values
        data.flush_changes(self._session)


class UserHandler(HandlerBase):
    _request: UserRequest
    _result: None
    response: OKResponse

    def _request_check(self) -> None:
        data.clean_expired_channel_user_cache(self._session)
        data.clean_expired_channel_cache(self._session)
        data.clean_expired_user_cache(self._session)
        self._validate_user_name()
        self._get_user()

    def _validate_user_name(self) -> None:
        user = data.get_user_cache_by_user_name(
            self._request.data.user_name, self._session
        )
        if user is not None:
            if (
                user.remote_ip != self._request.info.client_ip
                and user.remote_port != self._request.info.client_port
                and (datetime.now() - user.update_time).seconds > 120
            ):
                data.remove_user_cache(user, self._session)
            else:
                raise NickNameInUseException(
                    old_nick=self._request.data.user_name,
                    new_nick="*",
                    message="user name in use",
                )

    def _data_operate(self) -> None:
        if self._user is None:
            self._user = ChatUserCaches(
                server_id=self._request.info.server_id,
                remote_ip=self._request.info.client_ip,
                remote_port=self._request.info.client_port,
                user_name=self._request.data.user_name,
                nick_name=self._request.info.ip_addr,
                game_name="",
            )
            data.create_user_cache(self._user, self._session)
        else:
            if self._request.data.user_name:
                self._user.user_name = self._request.data.user_name
            data.db_flush(self._session)


class WhoHandler(HandlerBase):
    _request: WhoRequest
    _result: WhoResult
    response: WhoResponse

    def _data_operate(self) -> None:
        user = self._require_registered_user()
        request = self._request.data
        members = data.visible_members(
            self._session, user, request.channel_name, request.nick_name
        )
        self._result = WhoResult(
            infos=[
                WhoResult.WhoInfo(
                    user_name=row.user_name,
                    nick_name=row.display_name,
                    channel_name=row.channel_name,
                    public_ip_addr=(
                        str(row.remote_ip)
                        if row.display_name == user.display_name
                        else "unispy.net"
                    ),
                    role=ChannelMemberRole(row.role),
                    member_modes=[ChannelMemberMode(m) for m in row.member_modes],
                )
                for row in members
            ],
            request_type=request.request_type,
            channel_name=request.channel_name or "",
            nick_name=request.nick_name or "",
        )


class WhoIsHandler(HandlerBase):
    _request: WhoIsRequest
    _result: WhoIsResult
    response: WhoIsResponse

    def _data_operate(self) -> None:
        self._data: WhoIsResult = data.get_whois_result(
            self._request.data.nick_name, self._session
        )

    def _result_construct(self) -> None:
        self._result = self._data


# region Channel


class JoinHandler(ChannelHandlerBase):
    _request: JoinRequest
    _result: JoinResult
    response: JoinResponse

    def _request_check(self) -> None:
        self._get_user()
        self._check_user()

    def _data_operate(self) -> None:
        assert self._user is not None
        store = PeerChatMembership(self._session, self._user, self._request)
        result = ChatService.join_channel(store, create=store.create)
        name = self._request.data.channel_name
        if result is JoinDenied.FULL:
            raise ChannelIsFullException("Channel is full", name)
        if result is JoinDenied.INVITE_REQUIRED:
            raise InviteOnlyChanException(
                f"You can only join channel: {name} when you are in invite list", name
            )
        if result is JoinDenied.BANNED:
            raise BannedFromChanException(
                "can not join channel, because you are in ban list", name
            )
        if isinstance(result, JoinDenied):
            raise NoSuchChannelException("Channel unavailable", name)
        self._channel, self._channel_user = result
        self._channel_users_info = ChannelHelper.get_channel_all_nicks(
            self._channel, self._session
        )

    def _result_construct(self) -> None:
        assert self._channel_user
        assert isinstance(self._channel_user.nick_name, str)
        assert isinstance(self._channel_user.user_name, str)

        self._result = JoinResult(
            joiner_nick_name=self._channel_user.nick_name,
            joiner_user_name=self._channel_user.user_name,
            channel_name=self._request.data.channel_name,
        )


class GetChannelKeyHandler(ChannelHandlerBase):
    _request: GetChannelKeyRequest
    _result: GetChannelKeyResult
    response: GetChannelKeyResponse
    _values: list

    def _result_construct(self) -> None:
        assert self._channel
        assert isinstance(self._channel.key_values, dict)
        assert self._user
        assert isinstance(self._user.nick_name, str)
        assert isinstance(self._user.user_name, str)

        self._result = GetChannelKeyResult(
            channel_name=self._request.data.channel_name,
            key_values=dict(self._channel.key_values),
            nick_name=self._user.nick_name,
            user_name=self._user.user_name,
            cookie=self._request.data.cookie,
        )


class GetCKeyHandler(ChannelHandlerBase):
    _request: GetCKeyRequest
    _result: GetCKeyResult
    response: GetCKeyResponse

    def _data_operate(self) -> None:
        match self._request.data.request_type:
            case GetKeyRequestType.GET_CHANNEL_ALL_USER_KEY_VALUE:
                self.get_channel_all_user_key_value()
            case GetKeyRequestType.GET_CHANNEL_SPECIFIC_USER_KEY_VALUE:
                self.get_channel_specific_user_key_value()

    def get_channel_all_user_key_value(self):
        self._data = data.get_channel_user_caches_by_name(
            self._request.data.channel_name, self._session
        )

    def get_channel_specific_user_key_value(self):
        assert self._request.data.nick_name
        d = data.get_channel_user_cache_by_nick_name(
            self._request.data.channel_name, self._request.data.nick_name, self._session
        )
        if d is not None:
            self._data = [d]

    def _result_construct(self) -> None:
        if self._data is None:
            return
        infos = []
        for d in self._data:
            assert isinstance(d, ChatChannelUserCaches)
            assert isinstance(d.nick_name, str)
            assert isinstance(d.key_values, dict)
            info = GetCKeyResult.GetCKeyInfos(
                nick_name=d.nick_name, key_values=d.key_values
            )
            infos.append(info)

        self._result = GetCKeyResult(
            infos=infos,
            channel_name=self._request.data.channel_name,
            cookie=self._request.data.cookie,
            keys=self._request.data.keys,
        )


class KickHandler(ChannelHandlerBase):
    _request: KickRequest
    _result: KickResult
    response: KickResponse

    def _request_check(self) -> None:
        user = self._require_registered_user()
        name = self._request.data.channel_name
        # Serialize concurrent kicks before reading the old membership.
        self._channel = data.lock_channel(self._session, name)
        self._check_channel()
        members = data.get_channel_user_caches_by_name(name, self._session)
        self._channel_user = next(
            (
                m
                for m in members
                if m.nick_name == user.nick_name
                and m.server_id == user.server_id
                and m.remote_ip == user.remote_ip
                and m.remote_port == user.remote_port
            ),
            None,
        )
        if not self._channel_user or not self._channel_user.is_channel_operator:
            raise ChannelOperatorRequiredException("You're not channel operator", name)
        nick = self._request.data.kickee_nick_name
        self._kickee = next((m for m in members if m.nick_name == nick), None)
        if self._kickee is None:
            matches = [m for m in members if m.nick_name.lower() == nick.lower()]
            if len(matches) != 1:
                raise UserNotInChannelException("They aren't on that channel", name)
            self._kickee = matches[0]
        # The kicked player may be the last user on another frontend.
        self._recipients = set(routing.channel_servers(members)) - {
            self._request.info.server_id
        }

    def _data_operate(self) -> None:
        assert self._channel and self._channel_user and self._kickee
        ChannelHelper.kick(
            self._session, self._channel, self._channel_user, self._kickee
        )

    def _result_construct(self) -> None:
        assert self._channel_user and self._kickee
        self._result = KickResult(
            channel_name=self._request.data.channel_name,
            kicker_user_name=self._channel_user.user_name,
            kicker_nick_name=self._channel_user.nick_name,
            kickee_nick_name=self._kickee.nick_name,
            reason=self._request.data.reason,
        )

    def handle(self) -> None:
        super().handle()
        # Commit before notifying. The originating frontend delivers the HTTP
        # result locally, including when it has no broker connection.
        if self._recipients:
            event = KickNotification(
                sender_server_id=self._request.info.server_id,
                recipient_servers=list(self._recipients),
                message=self.response.result,
            )
            try:
                get_brocker().publish_message(event.model_dump_json())
            except SQLAlchemyError:
                self.logger.exception("KICK committed but remote delivery failed")


class ModeHandler(ChannelHandlerBase):
    _request: ModeRequest
    _result: ModeResult
    response: ModeResponse

    def _get_channel(self):
        self._channel = data.lock_channel(
            self._session, self._request.data.channel_name
        )

    def _data_operate(self) -> None:
        assert self._channel
        assert self._channel_user
        if self._request.data.changes:
            # set modes of channel
            ChannelHelper.change_modes(
                self._channel, self._channel_user, self._request, self._session
            )

    def _result_construct(self) -> None:
        # we send the response when type is GET_CHANNEL_MODES
        if not self._request.data.changes:
            assert self._channel
            state = channel_policy(self._channel)
            self._result = ModeResult(
                channel_name=self._channel.channel_name,  # type: ignore
                channel_modes=state.enabled,
                capacity=state.capacity,
                joiner_nick_name=self._user.nick_name,  # type: ignore
            )


class NamesHandler(ChannelHandlerBase):
    _request: NamesRequest
    _result: NamesResult
    response: NamesResponse

    def _request_check(self) -> None:
        self._get_user()
        self._check_user()

        self._get_channel()
        self._check_channel()

    def _data_operate(self) -> None:
        assert self._channel
        self._channel_users_info = ChannelHelper.get_channel_all_nicks(
            self._channel, self._session
        )

    def _result_construct(self) -> None:
        assert self._user
        assert isinstance(self._user.nick_name, str)
        nicks = []
        for nick in self._channel_users_info:
            data = NamesResultData(
                nick_name=nick.display_name,
                role=ChannelMemberRole(nick.role),
                member_modes=[ChannelMemberMode(m) for m in nick.member_modes],
            )
            nicks.append(data)

        self._result = NamesResult(
            channel_nicks=nicks,
            channel_name=self._request.data.channel_name,
            requester_nick_name=self._user.nick_name,
        )


class PartHandler(ChannelHandlerBase):
    _request: PartRequest
    _result: PartResult
    response: PartResponse

    def _data_operate(self) -> None:
        assert self._channel
        assert self._channel_user
        ChannelHelper.quit(self._channel, self._channel_user, self._session)

    def _result_construct(self) -> None:
        assert self._channel_user
        assert self._channel
        if TYPE_CHECKING:
            assert isinstance(self._channel_user.is_channel_creator, bool)
            assert isinstance(self._channel_user.is_channel_operator, bool)
            assert isinstance(self._channel.channel_name, str)
            assert isinstance(self._channel_user.nick_name, str)
            assert isinstance(self._channel_user.user_name, str)

        self._result = PartResult(
            leaver_nick_name=self._channel_user.nick_name,
            leaver_user_name=self._channel_user.user_name,
            is_channel_creator=self._channel_user.is_channel_creator,
            channel_name=self._channel.channel_name,
            reason=self._request.data.reason,
        )


class SetChannelKeyHandler(ChannelHandlerBase):
    _request: SetChannelKeyRequest
    _result: SetChannelKeyResult
    response: SetChannelKeyResponse

    def _request_check(self) -> None:
        super()._request_check()
        assert self._channel is not None
        assert self._channel_user is not None
        assert isinstance(self._channel_user.is_channel_operator, bool)
        if self._channel_user.is_channel_operator:
            ChannelHelper.update_channel_key_values(
                self._request.data.key_values, self._channel, self._session
            )

    def _result_construct(self) -> None:
        assert self._channel_user
        assert isinstance(self._channel_user.nick_name, str)
        assert isinstance(self._channel_user.user_name, str)

        self._result = SetChannelKeyResult(
            setter_nick_name=self._channel_user.nick_name,
            setter_user_name=self._channel_user.user_name,
            channel_name=self._request.data.channel_name,
            key_value=self._request.data.key_values,
        )


class SetCKeyHandler(ChannelHandlerBase):
    """
    todo check if set channel_user or user keyvalue or set for other channeluser keyvalue
    """

    _request: SetCKeyRequest
    _result: SetCKeyResult
    response: SetCKeyResponse

    def _data_operate(self) -> None:
        assert self._channel_user is not None
        self._channel_user.key_values = self._request.data.key_values
        data.flush_changes(self._session)

    def _result_construct(self) -> None:
        assert self._channel_user
        assert isinstance(self._channel_user.nick_name, str)
        assert isinstance(self._channel_user.user_name, str)
        assert self._request.data.cookie
        self._result = SetCKeyResult(
            setter_nick_name=self._channel_user.nick_name,
            setter_user_name=self._channel_user.user_name,
            channel_name=self._request.data.channel_name,
            key_value=self._request.data.key_values,
            cookie=self._request.data.cookie,
        )


class TopicHandler(ChannelHandlerBase):
    _request: TopicRequest
    _result: TopicResult
    response: TopicResponse

    def _data_operate(self) -> None:
        assert self._channel_user
        assert self._channel
        assert isinstance(self._channel_user.is_channel_operator, bool)
        if self._request.data.request_type is TopicRequestType.GET_CHANNEL_TOPIC:
            self._data: str = policies.channel(self._channel.channel_name).fields.get(
                "topic", self._channel.topic or ""
            )
        else:
            if not self._channel_user.is_channel_operator:
                raise NoSuchChannelException(
                    "inorder to set channel topic, you have to be channel operator",
                    self._request.data.channel_name,
                )
            assert self._request.data.channel_topic
            self._data = self._channel.topic = self._request.data.channel_topic
            data.flush_changes(self._session)

    def _result_construct(self) -> None:
        self._result = TopicResult(
            channel_name=self._request.data.channel_name, channel_topic=self._data
        )


# region Message


class AtmHandler(MessageHandlerBase):
    _request: AtmRequest
    _result: AtmResult
    response: AtmResponse

    def _result_construct(self) -> None:
        assert self._user is not None
        assert isinstance(self._user.nick_name, str)
        assert isinstance(self._user.user_name, str)

        self._result = AtmResult(
            sender_nick_name=self._user.nick_name,
            sender_user_name=self._user.user_name,
            target_name=self._request.data.target_name,
            message=self._request.data.message,
        )


class UtmHandler(MessageHandlerBase):
    _request: UtmRequest
    _result: UtmResult
    response: UtmResponse

    def _result_construct(self) -> None:
        assert self._user is not None
        assert isinstance(self._user.nick_name, str)
        assert isinstance(self._user.user_name, str)

        self._result = UtmResult(
            sender_nick_name=self._user.nick_name,
            sender_user_name=self._user.user_name,
            target_name=self._request.data.target_name,
            message=self._request.data.message,
        )


class NoticeHandler(MessageHandlerBase):
    _request: NoticeRequest
    _result: NoticeResult
    response: NoticeResponse

    def _result_construct(self) -> None:
        assert self._user is not None
        assert isinstance(self._user.nick_name, str)
        assert isinstance(self._user.user_name, str)

        self._result = NoticeResult(
            sender_nick_name=self._user.nick_name,
            sender_user_name=self._user.user_name,
            target_name=self._request.data.target_name,
            message=self._request.data.message,
        )


class PrivateHandler(MessageHandlerBase):
    _request: PrivateRequest
    _result: PrivateResult
    response: PrivateResponse
    _recipient: tuple[UUID, str] | None = None

    def _request_check(self) -> None:
        if self._request.data.type != MessageType.USER_MESSAGE:
            return super()._request_check()
        self._require_registered_user()
        nick = self._request.data.target_name
        if nick != self._request.data.channel_name:
            raise NoSuchNickException("No such nickname")
        self._recipient = routing.private_endpoint(self._session, nick)
        if self._recipient is None:
            raise NoSuchNickException("No such nickname")

    def handle(self) -> None:
        super().handle()
        if self._recipient:
            server, endpoint = self._recipient
            event = PrivateNotification(
                sender_server_id=self._request.info.server_id,
                recipient_server=server,
                recipient_endpoint=endpoint,
                message=self.response.result,
            )
            get_brocker().publish_message(event.model_dump_json())

    def _result_construct(self) -> None:
        assert self._user is not None
        assert isinstance(self._user.nick_name, str)
        assert isinstance(self._user.user_name, str)

        self._result = PrivateResult(
            sender_nick_name=self._user.nick_name,
            sender_user_name=self._user.user_name,
            target_name=self._request.data.target_name,
            message=self._request.data.message,
        )


class MessageBroadcastHandler:
    @staticmethod
    def check_destination(message: str, server_id: str):
        """Use the same envelope and membership checks for replay and live traffic."""
        request = chat_event.validate_json(message)
        if isinstance(request, (PrivateNotification, KillNotification)):
            targets = [request.recipient_server]
        elif isinstance(request, KickNotification):
            targets = request.recipient_servers
        else:
            with Session(get_engine()) as db:
                targets = routing.channel_servers(
                    data.get_channel_user_list_by_channel_name(
                        request.message.target_name, db
                    )
                )
        if server_id not in {str(item) for item in targets}:
            raise ValueError("Not a recipient")

    @staticmethod
    def broadcast_local(request: WebsocketMessage) -> None:
        with Session(get_engine()) as session:
            users = data.get_channel_user_list_by_channel_name(
                request.message.target_name, session
            )
            ids = routing.channel_servers(users)
        get_manager().broadcast(request, [str(server) for server in ids])

    @staticmethod
    def broadcast_global(request: WebsocketMessage) -> None:
        get_brocker().publish_message(request.model_dump_json())

    @staticmethod
    def handler_global_message(message: str):
        try:
            request = chat_event.validate_json(message)
            if isinstance(request, (PrivateNotification, KillNotification)):
                get_manager().broadcast(request, [str(request.recipient_server)])
            elif isinstance(request, KickNotification):
                get_manager().broadcast(
                    request, [str(s) for s in request.recipient_servers]
                )
            else:
                MessageBroadcastHandler.broadcast_local(request)
        except Exception as e:  # noqa: BLE001 - isolate broker callbacks
            GLOBAL_LOGGER.error(str(e))
