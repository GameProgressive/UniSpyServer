import hashlib

from backends.library.abstractions.contracts import OKResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.presence_connection_manager import data
from backends.protocols.gamespy.presence_connection_manager.requests import (
    AddBlockRequest,
    AddBuddyRequest,
    AuthAddBuddyRequest,
    BlockListRetriveRequest,
    BuddyListRetriveRequest,
    BuddyMessageFriendAddRequest,
    GetProfileRequest,
    KeepAliveRequest,
    LoginRequest,
    LogoutRequest,
    NewProfileRequest,
    NewUserRequest,
    RegisterCDKeyRequest,
    RegisterNickRequest,
    RemoveBlockRequest,
    StatusRequest,
)
from backends.protocols.gamespy.presence_connection_manager.responses import (
    BlockListRetriveResponse,
    BuddyListRetriveResponse,
    BuddyMessageFriendAddResponse,
    GetProfileResponse,
    LoginResponse,
    RegisterCDKeyResponse,
    RegisterNickResponse,
)
from core.contracts.presence_connection_manager.enums import (
    LoginStatus,
    LoginType,
    SdkRevisionType,
)
from core.contracts.presence_connection_manager.proof import generate_proof
from core.contracts.presence_connection_manager.results import (
    BlockListResult,
    BuddyListResult,
    BuddyMessageFriendAddResult,
    GetProfileResult,
    LoginData,
    LoginResult,
    RegisterCDKeyResult,
    RegisterNickResult,
)
from core.contracts.presence_search_player.exceptions import (
    GPLoginBadEmailException,
    GPLoginBadPasswordException,
    GPLoginBadPreAuthException,
    GPLoginException,
)

# region General


class KeepAliveHandler(HandlerBase):
    _request: KeepAliveRequest
    response: OKResponse

    def _data_operate(self) -> None:
        data.update_online_time(
            self._request.info.client_ip, self._request.info.client_port, self._session
        )


class LoginHandler(HandlerBase):
    _request: LoginRequest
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

        from .tickets import verify

        req = self._request.data
        assert req.auth_token is not None
        resolved = service.resolve(
            self._session, req.auth_token, req.partner_id, req.namespace_id
        )
        if resolved is None:
            raise GPLoginBadPreAuthException()
        proof_secret = hashlib.md5(resolved.partner_challenge.encode()).hexdigest()
        if not verify(req, proof_secret):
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
            password_hash=proof_secret,
            email_verified_flag=user.email_verified,
            banned_flag=user.banned or user.deleted,
            namespace_id=sub.namespace_id,
        )

    def _result_construct(self) -> None:
        if self._data is None:
            raise GPLoginException("login information is incorrect.")

        from .tickets import issue

        req = self._request.data
        ticket = issue(req, self._data)
        if ticket is None:
            raise GPLoginBadPasswordException()
        proof = generate_proof(
            req.user_data,
            req.type,
            req.partner_id,
            req.server_challenge,
            req.user_challenge,
            self._data.password_hash,
        )
        self._result = LoginResult(
            login_ticket=ticket,
            operation_id=req.operation_id,
            data=self._data.model_copy(update={"password_hash": ""}),
            user_data="",
            type=req.type,
            partner_id=req.partner_id,
            user_challenge=req.user_challenge,
            subprofile_id=self._data.subprofile_id,
            server_proof=proof,
            remote_auth_ids=(
                req.type == LoginType.AUTH_TOKEN
                and SdkRevisionType.GPIREMOTE_AUTH_IDS_NOTIFICATION in req.sdk_revision
            ),
        )


class LogoutHandler(HandlerBase):
    _request: LogoutRequest
    response: OKResponse

    def _data_operate(self) -> None:
        from .tickets import revoke

        if self._request.data.ticket:
            revoke(self._request.data.ticket)
        data.update_online_status(
            subprofile_id=self._request.data.subprofile_id,
            status=LoginStatus.DISCONNECTED,
            session=self._session,
        )


class NewUserHandler(HandlerBase):
    response: OKResponse

    def __init__(self, request: NewUserRequest) -> None:
        raise NotImplementedError("Use presence search player newuser router")
        super().__init__(request)
        # region Profile

        # region Buddy


class BuddyListRetriveHandler(HandlerBase):
    _request: BuddyListRetriveRequest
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


class BlockListRetriveHandler(HandlerBase):
    _request: BlockListRetriveRequest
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


class AddBuddyHandler(HandlerBase):
    _request: AddBuddyRequest
    response: OKResponse

    def _data_operate(self) -> None:
        data.add_buddy(
            self._request.data.subprofile_id,
            self._request.data.target_profile_id,
            self._request.data.reason,
            self._session,
        )


class BuddyMessageFriendAddHandler(HandlerBase):
    _request: BuddyMessageFriendAddRequest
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


class AuthAddBuddyHandler(HandlerBase):
    """
    authenticate the add buddy request
    """

    _request: AuthAddBuddyRequest

    def _data_operate(self) -> None:
        self._data = data.set_friendship_bidirectional(
            self._request.data.subprofile_id,
            self._request.data.receiver_profile_id,
            self._session,
        )


class AddBlockHandler(HandlerBase):
    _request: AddBlockRequest
    response: OKResponse

    def _data_operate(self) -> None:
        # TODO make session key functional!!
        data.add_block(
            self._request.data.subprofile_id,
            self._request.data.target_profile_id,
            self._session,
        )


class StatusHandler(HandlerBase):
    _request: StatusRequest
    response: OKResponse

    def _data_operate(self) -> None:
        data.update_status(
            self._request.data.subprofile_id,
            self._request.data.current_status,
            self._request.data.location_string,
            self._request.data.status_string,
            self._session,
        )


# region Profile


class GetProfileHandler(HandlerBase):
    _request: GetProfileRequest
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
    response: RegisterNickResponse

    def _data_operate(self):
        data.update_uniquenick(
            self._request.data.subprofile_id,
            self._request.data.unique_nick,
            self._session,
        )

    def _result_construct(self) -> None:
        self._result = RegisterNickResult(operation_id=self._request.data.operation_id)


class RemoveBlockHandler(HandlerBase):
    _request: RemoveBlockRequest

    def _data_operate(self) -> None:
        data.remove_block(
            self._request.data.subprofile_id,
            self._request.data.target_profile_id,
            self._session,
        )
