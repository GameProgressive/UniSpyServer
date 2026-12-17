from time import time

from core.contracts.presence_connection_manager.enums import CommandName, LoginStatus

from ..abstractions.handler import LoginedHandlerBase
from ..contracts.requests import SocialRequest
from ..contracts.responses import (
    DeleteProfileResponse,
    SocialErrorResponse,
    SocialNotificationResponse,
)
from ..contracts.results import (
    DeleteProfileResult,
    SocialNotificationResult,
    SocialResult,
)
from .client import Client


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
                    SocialResult(error=4, operation_id=self._request.operation_id)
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
                    SocialResult(error=0x903, operation_id=result.operation_id)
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
