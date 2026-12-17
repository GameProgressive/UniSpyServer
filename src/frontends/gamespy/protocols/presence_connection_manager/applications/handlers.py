from typing import final

from ..abstractions.handler import (
    CmdHandlerBase,
    LoginedHandlerBase,
)
from ..aggregates.enums import (
    CommandName,
    LoginStatus,
    SdkRevisionType,
)
from ..contracts.requests import (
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
    SdkRevisionRequest,
    StatusRequest,
)
from ..contracts.responses import (
    BlockListResponse,
    BuddyListResponse,
    BuddyMessageFriendAddResponse,
    GetProfileResponse,
    KeepAliveResponse,
    LoginResponse,
    NewProfileResponse,
    NewUserResponse,
    RegisterCDKeyResponse,
    RegisterNickResponse,
    SocialErrorResponse,
    SocialNotificationResponse,
)
from ..contracts.results import (
    BlockListResult,
    BuddyEventsResult,
    BuddyListResult,
    BuddyMessageFriendAddResult,
    GetProfileResult,
    KeepAliveResult,
    LoginResult,
    NewProfileResult,
    NewUserResult,
    RegisterCDKeyResult,
    RegisterNickResult,
    SocialResult,
)
from .client import (
    Client,
)

# region General


@final
class KeepAliveHandler(CmdHandlerBase):
    _request: KeepAliveRequest

    def __init__(self, client: Client, request: KeepAliveRequest) -> None:
        assert isinstance(request, KeepAliveRequest)
        super().__init__(client, request)

    def _response_construct(self) -> None:
        self._response = KeepAliveResponse(
            KeepAliveResult(operation_id=self._request.operation_id)
        )


@final
class LoginHandler(CmdHandlerBase):
    _request: LoginRequest
    _result: LoginResult
    _response: LoginResponse

    def __init__(self, client: Client, request: LoginRequest) -> None:
        assert isinstance(request, LoginRequest)
        request.server_challenge = client.info.server_challenge
        super().__init__(client, request)

    def _response_send(self) -> None:
        super()._response_send()
        self._client.info.login_ticket = self._result.login_ticket or ""
        self._client.info.proof_verified = bool(self._result.login_ticket)
        self._client.info.profile_id = self._result.data.profile_id
        self._client.info.namespace_id = self._result.data.namespace_id
        self._client.info.sdk_revision = self._request.sdk_revision
        self._client.info.user_id = self._result.data.user_id
        # * currently we make session key as subprofile id
        self._client.info.subprofile_id = self._result.subprofile_id
        self._client.info.login_status = LoginStatus.COMPLETED
        self._client.info.quiet_flags = self._request.quiet_mode_flags
        if self._result.presence:
            for event in self._result.presence.events:
                Client.deliver(event)
        sdk_req = SdkRevisionRequest(
            command_name=CommandName.LOGIN,
            raw_request="",
            operation_id=self._request.operation_id,
            request_dict={},
            user_id=self._result.data.user_id,
            profile_id=self._result.data.profile_id,
            subprofile_id=self._result.data.subprofile_id,
            namespace_id=self._result.data.namespace_id,
            sdk_revision=self._request.sdk_revision,
        )
        handler = SdkRevisionHandler(self._client, sdk_req)
        handler.handle()


class SessionHandler(LoginedHandlerBase):
    def _request_check(self) -> None:
        super()._request_check()
        info = self._client.info
        if (
            not info.proof_verified
            or getattr(self._request, "subprofile_id", info.subprofile_id)
            != info.subprofile_id
        ):
            self._client.send(
                SocialErrorResponse(
                    SocialResult(operation_id=self._request.operation_id or 0, error=4)
                )
            )
            raise ValueError("Invalid GP session")

    def _prepare_data(self) -> None:
        super()._prepare_data()
        self._temp_data["data"]["ticket"] = self._client.info.login_ticket


class EventHandler(SessionHandler):
    _result: BuddyEventsResult

    def _response_construct(self) -> None:
        if self._result.error:
            self._client.send(
                SocialErrorResponse(
                    SocialResult(
                        operation_id=self._result.operation_id, error=self._result.error
                    )
                )
            )
            return
        for event in self._result.events:
            Client.deliver(event)


@final
class LogoutHandler(EventHandler):
    _request: LogoutRequest
    _result: BuddyEventsResult

    def _response_construct(self) -> None:
        self._client.info.login_ticket = ""
        self._client.info.proof_verified = False
        self._client.info.login_status = LoginStatus.DISCONNECTED
        super()._response_construct()


@final
class NewUserHandler(CmdHandlerBase):
    _request: NewUserRequest
    _result: NewUserResult
    _response: NewUserResponse

    def __init__(self, client: Client, request: NewUserRequest) -> None:
        assert isinstance(request, NewUserRequest)
        super().__init__(client, request)


@final
class SdkRevisionHandler(CmdHandlerBase):
    _request: SdkRevisionRequest

    def __init__(self, client: Client, request: SdkRevisionRequest) -> None:
        assert isinstance(request, SdkRevisionRequest)
        super().__init__(client, request)
        self._is_fetching = False
        self._is_uploading = False

    def _response_construct(self) -> None:
        self._client.info.sdk_revision = self._request.sdk_revision
        if (
            SdkRevisionType.GPINEW_LIST_RETRIEVAL_ON_LOGIN
            in self._client.info.sdk_revision
        ):
            bdy = BuddyListRetriveHandler(
                self._client,
                BuddyListRetriveRequest(
                    **self._request.model_dump(),
                ),
            )
            bdy.handle()
            bl = BlockListRetriveHandler(
                self._client,
                BlockListRetriveRequest(
                    **self._request.model_dump(),
                ),
            )
            bl.handle()
        # A pending request is delivered on login even for legacy clients.
        BuddyMessageFriendAddHandler(
            self._client, BuddyMessageFriendAddRequest(**self._request.model_dump())
        ).handle()
        if SdkRevisionType.GPINEW_STATUS_NOTIFICATION in self._client.info.sdk_revision:
            BuddyStatusRetrieveHandler(
                self._client, BuddyStatusRetrieveRequest(**self._request.model_dump())
            ).handle()


@final
class AddBuddyHandler(EventHandler):
    _request: AddBuddyRequest
    _result: BuddyEventsResult


@final
class AuthAddBuddyHandler(EventHandler):
    _request: AuthAddBuddyRequest
    _result: BuddyEventsResult


@final
class BlockListRetriveHandler(SessionHandler):
    _request: BlockListRetriveRequest
    _result: BlockListResult
    _response: BlockListResponse


@final
class BuddyListRetriveHandler(SessionHandler):
    _request: BuddyListRetriveRequest
    _result: BuddyListResult
    _response: BuddyListResponse


# region Buddy Message


@final
class BuddyMessageFriendAddHandler(SessionHandler):
    """
    retrive the friend add request from server
    """

    _request: BuddyMessageFriendAddRequest
    _result: BuddyMessageFriendAddResult
    _response: BuddyMessageFriendAddResponse

    def _response_construct(self) -> None:
        if self._result.data:
            super()._response_construct()


@final
class StatusHandler(EventHandler):
    _request: StatusRequest
    _result: BuddyEventsResult


@final
class BuddyStatusRetrieveHandler(EventHandler):
    _request: BuddyStatusRetrieveRequest
    _result: BuddyEventsResult

    def _response_construct(self) -> None:
        for event in self._result.events:
            self._client.send(SocialNotificationResponse(event))


@final
class AddBlockHandler(EventHandler):
    _request: AddBlockRequest
    _result: BuddyEventsResult


@final
class RemoveBlockHandler(EventHandler):
    _request: RemoveBlockRequest
    _result: BuddyEventsResult


@final
class GetProfileHandler(CmdHandlerBase):
    _request: GetProfileRequest
    _result: GetProfileResult
    _response: GetProfileResponse

    def __init__(self, client: Client, request: GetProfileRequest) -> None:
        assert isinstance(request, GetProfileRequest)
        super().__init__(client, request)


@final
class NewProfileHandler(CmdHandlerBase):
    _request: NewProfileRequest
    _result: NewProfileResult
    _response: NewProfileResponse

    def __init__(self, client: Client, request: NewProfileRequest) -> None:
        assert isinstance(request, NewProfileRequest)
        super().__init__(client, request)


@final
class RegisterCDKeyHandler(CmdHandlerBase):
    _request: RegisterCDKeyRequest
    _result: RegisterCDKeyResult
    _response: RegisterCDKeyResponse

    def __init__(self, client: Client, request: RegisterCDKeyRequest) -> None:
        assert isinstance(request, RegisterCDKeyRequest)
        super().__init__(client, request)


@final
class RegisterNickHandler(CmdHandlerBase):
    _request: RegisterNickRequest
    _result: RegisterNickResult
    _response: RegisterNickResponse

    def __init__(self, client: Client, request: RegisterNickRequest) -> None:
        assert isinstance(request, RegisterNickRequest)
        super().__init__(client, request)
