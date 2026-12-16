from time import time

from core.contracts.presence_connection_manager.enums import CommandName, LoginStatus
from core.contracts.presence_connection_manager.social import SocialResult
from frontends.gamespy.library.extentions.password_encoder import process_password

from ..abstractions.handler import LoginedHandlerBase
from .client import Client


def packet(fields: dict[str, object]) -> bytes:
    return (
        "".join(f"\\{key}\\{value}" for key, value in fields.items()) + "\\final\\"
    ).encode()


class SocialHandler(LoginedHandlerBase):
    _result: SocialResult

    def _request_check(self) -> None:
        super()._request_check()
        info = self._client.info
        if not info.proof_verified or self._request.request_dict.get(
            "sesskey", str(info.subprofile_id)
        ) != str(info.subprofile_id):
            self._client.connection.send(
                packet({"error": "", "err": 4, "id": self._request.operation_id})
            )
            raise ValueError("Invalid GP session")

    def _prepare_data(self) -> None:
        super()._prepare_data()
        info = self._client.info
        data = self._temp_data["data"]
        data.update(
            ticket=info.login_ticket, actor=info.subprofile_id, profile=info.profile_id
        )
        fields = data["request_dict"]
        if self._request.command_name == CommandName.UPDATEUI and (
            "passwordenc" in fields or "password" in fields
        ):
            data["password_hash"] = process_password(fields)
            data["raw_request"] = ""
            for key in ("password", "passwordenc"):
                fields.pop(key, None)

    def _response_construct(self) -> None:
        result = self._result
        info = self._client.info
        if result.error:
            self._client.connection.send(
                packet({"error": "", "err": result.error, "id": result.operation_id})
            )
            return
        if not result.recipients:
            return
        if result.status:
            payload = packet({"bsi": "", "profile": info.profile_id, **result.status})
        else:
            payload = packet(
                {
                    "bm": result.kind,
                    "f": info.profile_id,
                    "date": int(time()),
                    "msg": result.message,
                }
            )
        delivered = False
        for other in list(Client.client_pool.values()):
            peer = other.info
            if (
                peer.login_status == LoginStatus.COMPLETED
                and peer.proof_verified
                and peer.namespace_id == info.namespace_id
                and peer.profile_id in result.recipients
            ):
                other.connection.send(payload)
                delivered = True
        if not delivered and result.kind:
            self._client.connection.send(
                packet({"error": "", "err": 0x903, "id": result.operation_id})
            )


class UpdateProfileHandler(SocialHandler):
    _result: SocialResult


class UpdateUserInfoHandler(SocialHandler):
    _result: SocialResult


class DelBuddyHandler(SocialHandler):
    _result: SocialResult


class BuddyMessageHandler(SocialHandler):
    _result: SocialResult


class StatusInfoHandler(SocialHandler):
    _result: SocialResult


class InviteToHandler(SocialHandler):
    _result: SocialResult


class PlayerInviteHandler(SocialHandler):
    _result: SocialResult
