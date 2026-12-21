from time import time

from backends.library.abstractions.contracts import OKResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.presence_search_player.handlers import (
    NewUserHandler as RegisterAccount,
)
from backends.protocols.gamespy.presence_search_player.requests import (
    NewUserRequest as RegistrationRequest,
)
from backends.services import game_auth, client_sessions
from core.contracts.presence_connection_manager.enums import (
    LoginStatus,
    LoginType,
)
from core.contracts.presence_connection_manager.results import (
    BlockListResult,
    BuddyListResult,
    BuddyMessageFriendAddResult,
    GetProfileResult,
    LoginData,
    LoginResult,
    NewUserResult,
    RegisterCDKeyResult,
    RegisterNickResult,
)
from core.contracts.presence_connection_manager.social import (
    BuddyEvent,
    BuddyEventsResult,
)
from core.contracts.presence_search_player.exceptions import (
    GPLoginBadEmailException,
    GPLoginBadPasswordException,
    GPLoginBadPreAuthException,
    GPLoginException,
)

from . import data
from .notifications import publish
from .requests import (
    AddBlockRequest,
    AddBuddyRequest,
    AuthAddBuddyRequest,
    BlockListRetriveRequest,
    BuddyListRetriveRequest,
    BuddyMessageFriendAddRequest,
    BuddyStatusRetrieveRequest,
    GetProfileRequest,
    KeepAliveRequest,
    LoginRequest,
    LogoutRequest,
    NewProfileRequest,
    NewUserRequest,
    RegisterCDKeyRequest,
    RegisterNickRequest,
    RemoveBlockRequest,
    SessionRequest,
    StatusRequest,
)
from .responses import (
    BlockListRetriveResponse,
    BuddyEventsResponse,
    BuddyListRetriveResponse,
    BuddyMessageFriendAddResponse,
    GetProfileResponse,
    LoginResponse,
    NewUserResponse,
    RegisterCDKeyResponse,
    RegisterNickResponse,
)
from .tickets import resolve, revoke

# region General


class KeepAliveHandler(HandlerBase):
    _request: KeepAliveRequest
    _result: None
    response: OKResponse

    def _data_operate(self) -> None:
        data.update_online_time(
            self._request.info.client_ip, self._request.info.client_port, self._session
        )


class LoginHandler(HandlerBase):
    _request: LoginRequest
    _result: LoginResult
    _data: LoginData | None
    response: LoginResponse

    def _data_operate(self) -> None:
        if self._request.data.type == LoginType.NICK_EMAIL:
            self._nick_email_login()
        elif self._request.data.type == LoginType.UNIQUENICK_NAMESPACE_ID:
            self._unique_nick_login()
        elif self._request.data.type == LoginType.AUTH_TOKEN:
            self._auth_token_login()
        else:
            raise ValueError("Request type not valid")

    def _nick_email_login(self) -> None:
        assert self._request.data.email is not None
        assert self._request.data.nick is not None
        self._data = data.get_user_infos_by_nick_email(
            self._request.data.nick, self._request.data.email, self._session
        )
        if not self._data:
            raise GPLoginBadEmailException(
                f"email: {self._request.data.email} is invalid."
            )

    def _unique_nick_login(self) -> None:
        assert self._request.data.unique_nick is not None
        assert self._request.data.namespace_id is not None
        self._data = data.get_user_infos_by_uniquenick_namespace_id(
            self._request.data.unique_nick,
            self._request.data.namespace_id,
            self._session,
        )

    def _auth_token_login(self) -> None:
        from backends.protocols.gamespy.partner import provision
        from backends.services.partner_auth import service

        from .tickets import owns_account_grant

        req = self._request.data
        assert req.auth_token is not None
        shared = client_sessions.persona(
            self._session, req.partner_id, req.namespace_id
        )
        resolved = shared or service.resolve(
            self._session, req.auth_token, req.partner_id, req.namespace_id
        )
        if resolved is None:
            raise GPLoginBadPreAuthException()
        if not shared and not owns_account_grant(req, resolved.partner_challenge):
            raise GPLoginBadPreAuthException()
        account = provision(self._session, resolved, req.game_name, req.product_id)
        if account is None:
            raise GPLoginBadPreAuthException()
        user, profile, sub = account
        # A resolver can replace the SDK's placeholder context.
        req.partner_id = resolved.partnerid
        if req.user_id not in (None, 0, user.id) or req.profile_id not in (
            None,
            0,
            profile.id,
        ):
            raise GPLoginBadPreAuthException()
        self._data = LoginData(
            user_id=user.id,
            profile_id=profile.id,
            subprofile_id=sub.id,
            nick=profile.nick,
            email=user.email,
            unique_nick=sub.unique_nick or profile.nick,
            password_hash="",
            email_verified_flag=user.email_verified,
            banned_flag=user.banned or user.deleted,
            namespace_id=sub.namespace_id,
        )

    def _result_construct(self) -> None:
        if self._data is None:
            raise GPLoginException("login information is incorrect.")

        from .tickets import owns_account_grant, save

        req = self._request.data
        if self._data.banned_flag:
            raise GPLoginBadPasswordException()
        if client_sessions.linked(
            self._session, "gamespy", self._data.user_id
        ) or game_auth.matches_marker(self._data.password_hash):
            pass
        elif self._data.password_hash.startswith(game_auth.PREFIX):
            if req.type == LoginType.AUTH_TOKEN or not self._request.info.authenticator:
                raise GPLoginBadPasswordException()
            if not game_auth.redeem(
                self._data.email,
                "code",
                self._request.info.authenticator,
                self._data.password_hash,
            ):
                raise GPLoginBadPasswordException()
        else:
            if req.type != LoginType.AUTH_TOKEN and (
                game_auth.remote()
                or not owns_account_grant(req, self._data.password_hash)
            ):
                raise GPLoginBadPasswordException()
        ticket = req.issued_token
        if not ticket:
            raise GPLoginBadPasswordException()
        client_sessions.opened(
            self._session, self._data.profile_id, account=self._data.user_id
        )
        save(ticket, self._data.profile_id, self._session)
        client_sessions.offer(self._session, ticket)
        data.update_online_status(
            self._data.subprofile_id, LoginStatus.COMPLETED, self._session
        )
        presence = BuddyEventsResult(
            operation_id=req.operation_id,
            events=data.status_events(
                self._data.profile_id, self._data.namespace_id, False, self._session
            ),
        )
        publish(presence, self._session)
        self._result = LoginResult(
            presence=presence,
            login_ticket=ticket,
            operation_id=req.operation_id,
            data=self._data.model_copy(update={"password_hash": ""}),
            user_data="",
            type=req.type,
            partner_id=req.partner_id,
            user_challenge="",
            subprofile_id=self._data.subprofile_id,
            server_proof=None,
        )


class SessionHandler(HandlerBase):
    _request: SessionRequest

    def _request_check(self) -> None:
        req = self._request.data
        state = client_sessions.current.get()
        pid = (
            state.get("profile")
            if state
            else resolve(self._request.data.ticket, self._session)
        )
        client_sessions.require_profile(pid)
        if pid is None:
            raise GPLoginBadPreAuthException()
        actor = getattr(req, "subprofile_id", None)
        if actor is not None:
            self.actor = data.get_subprofile_by_id(actor, self._session)
            if self.actor.profile_id != pid:
                raise GPLoginBadPreAuthException()
        elif getattr(req, "profile_id", None) != pid:
            raise GPLoginBadPreAuthException()


class EventHandler(SessionHandler):
    def _result_construct(self) -> None:
        assert isinstance(self._result, BuddyEventsResult)
        publish(self._result, self._session)


class LogoutHandler(EventHandler):
    _request: LogoutRequest
    _result: BuddyEventsResult
    response: BuddyEventsResponse

    def _data_operate(self) -> None:
        client_sessions.logout(self._session)
        if resolve(self._request.data.ticket, self._session) == self.actor.profile_id:
            revoke(self._request.data.ticket, self._session)
        data.update_online_status(
            self.actor.id, LoginStatus.DISCONNECTED, self._session
        )
        self._result = BuddyEventsResult(
            operation_id=self._request.data.operation_id,
            events=data.status_events(
                self.actor.profile_id, self.actor.namespace_id, False, self._session
            ),
        )


class NewUserHandler(HandlerBase):
    _request: NewUserRequest
    _result: NewUserResult
    response: NewUserResponse

    def _data_operate(self) -> None:
        registration = RegisterAccount(
            RegistrationRequest(info=self._request.info, data=self._request.data)
        )
        registration.handle_in_session(self._session)
        account = registration.response.result
        self._result = NewUserResult(
            operation_id=self._request.data.operation_id,
            user_id=account.user_id,
            profile_id=account.profile_id,
        )


class BuddyStatusRetrieveHandler(SessionHandler):
    _request: BuddyStatusRetrieveRequest
    _result: BuddyEventsResult
    response: BuddyEventsResponse

    def _data_operate(self) -> None:
        req = self._request.data
        self._result = BuddyEventsResult(
            operation_id=req.operation_id,
            events=data.status_events(
                req.profile_id, req.namespace_id, True, self._session
            ),
        )


class BuddyListRetriveHandler(SessionHandler):
    _request: BuddyListRetriveRequest
    _result: BuddyListResult
    response: BuddyListRetriveResponse

    def _data_operate(self) -> None:
        self.data = data.get_buddy_list(
            self._request.data.profile_id,
            self._request.data.namespace_id,
            self._session,
        )

    def _result_construct(self) -> None:
        self._result = BuddyListResult(
            profile_ids=self.data, operation_id=self._request.data.operation_id
        )


class BlockListRetriveHandler(SessionHandler):
    _request: BlockListRetriveRequest
    _result: BlockListResult
    response: BlockListRetriveResponse

    def _data_operate(self) -> None:
        self.data = data.get_block_list(
            self._request.data.profile_id,
            self._request.data.namespace_id,
            self._session,
        )

    def _result_construct(self) -> None:
        self._result = BlockListResult(
            profile_ids=self.data, operation_id=self._request.data.operation_id
        )


class AddBuddyHandler(EventHandler):
    _request: AddBuddyRequest
    _result: BuddyEventsResult
    response: BuddyEventsResponse

    def _data_operate(self) -> None:
        req = self._request.data
        row = data.add_buddy(
            req.subprofile_id, req.target_profile_id, req.reason, self._session
        )
        event = BuddyEvent(
            operation_id=req.operation_id,
            namespace=row.namespace_id,
            sender_id=row.sender_profile_id,
            recipients=[row.receiver_profile_id],
            timestamp=int(row.update_time.timestamp()),
            kind=2,
            message=row.reason,
            signature=data.request_reference(row),
            status={},
        )
        self._result = BuddyEventsResult(operation_id=req.operation_id, events=[event])


class BuddyMessageFriendAddHandler(SessionHandler):
    _request: BuddyMessageFriendAddRequest
    _result: BuddyMessageFriendAddResult
    response: BuddyMessageFriendAddResponse

    def _data_operate(self) -> None:
        self._data = data.get_friend_add_info(
            self._request.data.profile_id,
            self._request.data.namespace_id,
            self._session,
        )

    def _result_construct(self) -> None:
        self._result = BuddyMessageFriendAddResult(
            operation_id=self._request.data.operation_id, data=self._data
        )


class AuthAddBuddyHandler(EventHandler):
    _request: AuthAddBuddyRequest
    _result: BuddyEventsResult
    response: BuddyEventsResponse

    def _data_operate(self) -> None:
        req = self._request.data
        sender = req.receiver_profile_id
        data.set_friendship_bidirectional(
            req.subprofile_id, sender, req.sig, self._session
        )
        pid, ns = self.actor.profile_id, self.actor.namespace_id
        events = [
            BuddyEvent(
                operation_id=req.operation_id,
                namespace=ns,
                sender_id=pid,
                recipients=[sender],
                timestamp=int(time()),
                kind=4,
                message="",
                status={},
            )
        ]
        events.extend(data.pair_status(pid, sender, ns, self._session))
        self._result = BuddyEventsResult(operation_id=req.operation_id, events=events)


class AddBlockHandler(EventHandler):
    _request: AddBlockRequest
    _result: BuddyEventsResult
    response: BuddyEventsResponse

    def _data_operate(self) -> None:
        req = self._request.data
        added = data.add_block(req.subprofile_id, req.target_profile_id, self._session)
        self._result = BuddyEventsResult(
            operation_id=req.operation_id,
            error=None if added else "block_failed",
            events=(
                data.pair_status(
                    self.actor.profile_id,
                    req.target_profile_id,
                    self.actor.namespace_id,
                    self._session,
                    hidden=True,
                )
                if added
                else []
            ),
        )


class StatusHandler(EventHandler):
    _request: StatusRequest
    _result: BuddyEventsResult
    response: BuddyEventsResponse

    def _data_operate(self) -> None:
        data.update_status(
            self._request.data.subprofile_id,
            self._request.data.current_status,
            self._request.data.location_string,
            self._request.data.status_string,
            self._session,
        )
        self._result = BuddyEventsResult(
            operation_id=self._request.data.operation_id or 0,
            events=data.status_events(
                self.actor.profile_id, self.actor.namespace_id, False, self._session
            ),
        )


# region Profile


class GetProfileHandler(HandlerBase):
    _request: GetProfileRequest
    _result: GetProfileResult
    response: GetProfileResponse

    def _data_operate(self) -> None:
        self.data = data.get_profile_infos(
            profile_id=self._request.data.profile_id,
            subprofile_id=self._request.data.subprofile_id,
            session=self._session,
        )

    def _result_construct(self) -> None:
        self._result = GetProfileResult(
            user_profile=self.data, operation_id=self._request.data.operation_id
        )


class NewProfileHandler(HandlerBase):
    """
    update a exist profile
    """

    _request: NewProfileRequest
    _result: None
    response: OKResponse

    def _data_operate(self) -> None:
        # TODO finish old nick is none, create a nick function
        assert self._request.data.old_nick

        data.update_new_nick(
            self._request.data.subprofile_id,
            self._request.data.old_nick,
            self._request.data.new_nick,
            self._session,
        )


class RegisterCDKeyHandler(HandlerBase):
    _request: RegisterCDKeyRequest
    _result: RegisterCDKeyResult
    response: RegisterCDKeyResponse

    def _data_operate(self):
        data.update_cdkey(
            self._request.data.subprofile_id,
            self._request.data.cdkey_enc,
            self._session,
        )

    def _result_construct(self) -> None:
        self._result = RegisterCDKeyResult(operation_id=self._request.data.operation_id)


class RegisterNickHandler(HandlerBase):
    """
    some game will not register uniquenick when create a new account, it will update its uniquenick later
    """

    _request: RegisterNickRequest
    _result: RegisterNickResult
    response: RegisterNickResponse

    def _data_operate(self):
        data.update_uniquenick(
            self._request.data.subprofile_id,
            self._request.data.unique_nick,
            self._session,
        )

    def _result_construct(self) -> None:
        self._result = RegisterNickResult(operation_id=self._request.data.operation_id)


class RemoveBlockHandler(EventHandler):
    _request: RemoveBlockRequest
    _result: BuddyEventsResult
    response: BuddyEventsResponse

    def _data_operate(self) -> None:
        removed = data.remove_block(
            self._request.data.subprofile_id,
            self._request.data.target_profile_id,
            self._session,
        )

        self._result = BuddyEventsResult(
            operation_id=self._request.data.operation_id,
            error=None if removed else "unblock_failed",
            events=(
                data.pair_status(
                    self.actor.profile_id,
                    self._request.data.target_profile_id,
                    self.actor.namespace_id,
                    self._session,
                )
                if removed
                else []
            ),
        )
