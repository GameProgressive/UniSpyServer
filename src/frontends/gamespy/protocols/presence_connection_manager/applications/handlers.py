from time import time
from typing import final

from frontends.gamespy.library.gp_tickets import ticket_or_empty

from ..abstractions.handler import (
    CmdHandlerBase,
    LoginedHandlerBase,
)
from ..aggregates.enums import (
    CommandName,
    LoginStatus,
    LoginType,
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
    SocialRequest,
    StatusRequest,
)
from ..contracts.responses import (
    BlockListResponse,
    BuddyListResponse,
    BuddyMessageFriendAddResponse,
    DeleteProfileResponse,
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
    DeleteProfileResult,
    GetProfileResult,
    KeepAliveResult,
    LoginResult,
    NewProfileResult,
    NewUserResult,
    RegisterCDKeyResult,
    RegisterNickResult,
    SocialNotificationResult,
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
        from frontends.verification.login import prepare_login

        request.server_challenge = client.info.server_challenge
        request._local_proof = prepare_login(request)
        super().__init__(client, request)

    def _prepare_data(self) -> None:
        super()._prepare_data()
        data = self._temp_data["data"]
        data["request_dict"] = {}
        data.update(user_challenge="", server_challenge="", response="")

    def _data_operate(self) -> None:
        super()._data_operate()
        self._result.remote_auth_ids = (
            self._request.type == LoginType.AUTH_TOKEN
            and SdkRevisionType.GPIREMOTE_AUTH_IDS_NOTIFICATION
            in self._request.sdk_revision
        )
        if self._request._local_proof:
            self._result.server_proof = self._request._local_proof

    def _response_send(self) -> None:
        super()._response_send()
        self._client.info.login_ticket = ticket_or_empty(
            self._result.login_ticket or ""
        )
        self._client.info.proof_verified = bool(self._client.info.login_ticket)
        from frontends.verification.local import remember

        remember(
            "gp_session",
            self._result.data.email.casefold(),
            self._client.info.login_ticket,
        )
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
                    SocialResult(
                        operation_id=self._request.operation_id or 0,
                        error="unauthorized",
                    )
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

    def _data_operate(self) -> None:
        from frontends.verification.local import remember

        super()._data_operate()
        req = self._request
        remember("gpcm", f"{req.nick}@{req.email}", req.password)
        if req.uniquenick:
            remember("gpcm", req.uniquenick, req.password)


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


class SocialHandler(LoginedHandlerBase):
    _request: SocialRequest
    _result: SocialResult

    def _request_check(self) -> None:
        super()._request_check()
        info = self._client.info
        if not info.proof_verified or self._request.session_key not in (
            None,
            str(info.subprofile_id),
        ):
            self._client.send(
                SocialErrorResponse(
                    SocialResult(
                        error="unauthorized", operation_id=self._request.operation_id
                    )
                )
            )
            raise ValueError("Invalid GP session")

    def _prepare_data(self) -> None:
        super()._prepare_data()
        info = self._client.info
        data = self._temp_data["data"]
        data.update(
            ticket=info.login_ticket, actor=info.subprofile_id, profile=info.profile_id
        )

    def _response_construct(self) -> None:
        result = self._result
        info = self._client.info
        if result.error:
            self._client.send(SocialErrorResponse(result))
            return
        cmd = self._request.command_name
        if cmd == CommandName.QUIET:
            info.quiet_flags = result.quiet_flags
            return
        if cmd == CommandName.DELPROFILE:
            info.proof_verified = False
            self._client.send(
                DeleteProfileResponse(
                    DeleteProfileResult(
                        operation_id=result.operation_id,
                        reply_id=self._request.delete_operation_id,
                    )
                )
            )
            self._client.connection.disconnect()
            return
        if not result.recipients:
            return
        fields = self._request.request_dict
        if cmd == CommandName.STATUSINFO:
            result.status = {**self._request.status_fields, "rstatus": result.message}
        elif cmd == CommandName.REVOKE:
            result.kind = 6
            result.message = "I have revoked you from my list.|signed|d41d8cd98f00b204e9800998ecf8427e"
        elif cmd == CommandName.PINVITE:
            result.kind = 101
            result.message = f"|p|{int(fields.get('productid', 0))}|l|{result.message}"
        elif cmd == CommandName.BM:
            result.kind = int(fields.get("bm") or 1)
            if result.kind not in (1, 5, 102, 103):
                result.error = "invalid_message"
                self._client.send(SocialErrorResponse(result))
                return
            result.message = fields.get("msg", "")
        notification = SocialNotificationResponse(
            SocialNotificationResult(
                operation_id=result.operation_id,
                sender_id=info.profile_id,
                timestamp=int(time()),
                kind=result.kind,
                message=result.message,
                status=result.status,
            )
        )
        notification.build()
        payload = notification.sending_buffer.encode()
        delivered = False
        for other in list(Client.client_pool.values()):
            peer = other.info
            if (
                peer.login_status == LoginStatus.COMPLETED
                and peer.proof_verified
                and peer.namespace_id == info.namespace_id
                and peer.profile_id in result.recipients
            ):
                delivered = True
                mask = {1: 1, 101: 1, 5: 2, 2: 4, 4: 4, 6: 4}.get(result.kind, 0)
                if not peer.quiet_flags & mask:
                    other.connection.send(payload)
        if not delivered and result.kind and cmd != CommandName.REVOKE:
            self._client.send(
                SocialErrorResponse(
                    SocialResult(
                        error="delivery_failed", operation_id=result.operation_id
                    )
                )
            )


class UpdateProfileHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult


class UpdateUserInfoHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult


class DelBuddyHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult


class BuddyMessageHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult


class StatusInfoHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult


class InviteToHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult


class PlayerInviteHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult


class QuietHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult


class RevokeHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult


class DeleteProfileHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
