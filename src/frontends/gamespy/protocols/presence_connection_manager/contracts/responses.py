from typing import final

from frontends.gamespy.library.extentions.gamespy_ramdoms import (
    StringType,
    generate_random_string,
)
from frontends.verification.buddy import sign

from ..abstractions.contracts import (
    ResponseBase,
)
from ..aggregates.enums import (
    BuddyMessageType,
)
from ..aggregates.login_challenge import (
    SERVER_CHALLENGE,
    generate_proof,
)
from ..applications.client import (
    LOGIN_TICKET,
)
from .requests import (
    GetProfileRequest,
    LoginRequest,
    NewProfileRequest,
    NewUserRequest,
)
from .results import (
    AddBuddyResult,
    BlockListResult,
    BuddyEvent,
    BuddyListResult,
    BuddyMessageAuthResult,
    BuddyMessageDataBase,
    BuddyMessageFriendAddResult,
    BuddyMessageResult,
    BuddyMessageResultBase,
    BuddyMessageRevokResult,
    BuddyMessageUTMResult,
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
    StatusInfoResult,
)

# region General


class KeepAliveResponse(ResponseBase):
    _result: KeepAliveResult

    def __init__(self, result: KeepAliveResult) -> None:
        assert isinstance(result, KeepAliveResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = "\\ka\\final\\"


class LoginResponse(ResponseBase):
    _request: LoginRequest
    _result: LoginResult

    def __init__(self, result: LoginResult) -> None:
        super().__init__(result)

        assert isinstance(result, LoginResult)

    def build(self) -> None:
        # Archived SDK packet fixtures predate backend-generated proofs.
        response_proof = self._result.server_proof or generate_proof(
            self._result.user_data,
            self._result.type,
            self._result.partner_id,
            SERVER_CHALLENGE,
            self._result.user_challenge,
            self._result.data.password_hash,
        )
        self.sending_buffer = ""
        if self._result.remote_auth_ids:
            self.sending_buffer = f"\\rar\\namespaceid\\{self._result.data.namespace_id}\\partnerid\\{self._result.partner_id}\\final\\"
        self.sending_buffer += f"\\lc\\2\\sesskey\\{self._result.subprofile_id}\\proof\\{response_proof}\\userid\\{self._result.data.user_id}\\profileid\\{self._result.data.profile_id}"

        if self._result.data.unique_nick is not None:
            self.sending_buffer += "\\uniquenick\\" + self._result.data.unique_nick

        self.sending_buffer += f"\\lt\\{self._result.login_ticket or LOGIN_TICKET}"
        self.sending_buffer += f"\\id\\{self._result.operation_id}\\final\\"


class NewUserResponse(ResponseBase):
    _request: NewUserRequest
    _result: NewUserResult

    def __init__(self, result: NewUserResult) -> None:
        super().__init__(result)

        assert isinstance(result, NewUserResult)

    def build(self) -> None:
        self.sending_buffer = f"\\nur\\userid\\{self._result.user_id}\\profileid\\{self._result.profile_id}\\id\\{self._result.operation_id}\\final\\"


# region Buddy


class AddBuddyResponse(ResponseBase):
    _result: AddBuddyResult

    def __init__(self, result: AddBuddyResult) -> None:
        assert isinstance(result, AddBuddyResult)
        super().__init__(result)

    def build(self) -> None:
        result = self._result
        self.sending_buffer = (
            f"\\bm\\2\\f\\{result.sender_id}\\date\\{result.timestamp}"
            f"\\msg\\|signed|{result.signature}\\final\\"
        )


class BlockListResponse(ResponseBase):
    _result: BlockListResult

    def __init__(self, result: BlockListResult) -> None:
        assert isinstance(result, BlockListResult)
        super().__init__(result)

    def build(self) -> None:
        # \blk\< num in list >\list\< profileid list - comma delimited >\final\
        self.sending_buffer = f"\\blk\\{len(self._result.profile_ids)}\\list\\"
        self.sending_buffer += ",".join(str(pid) for pid in self._result.profile_ids)
        self.sending_buffer += "\\final\\"


class BuddyListResponse(ResponseBase):
    _result: BuddyListResult

    def __init__(self, result: BuddyListResult) -> None:
        assert isinstance(result, BuddyListResult)
        super().__init__(result)

    def build(self) -> None:
        # \bdy\< num in list >\list\< profileid list - comma delimited >\final\
        self.sending_buffer = f"\\bdy\\{len(self._result.profile_ids)}\\list\\"
        self.sending_buffer += ",".join(str(pid) for pid in self._result.profile_ids)
        self.sending_buffer += "\\final\\"


# region Buddy Message (no operation id needed)
class BuddyMessageResponseBase(ResponseBase):
    _result: BuddyMessageResultBase

    def __init__(self, result: BuddyMessageResultBase) -> None:
        assert isinstance(result, BuddyMessageResultBase)
        super().__init__(result)

    _type: BuddyMessageType

    def build(self) -> None:
        self.sending_buffer = ""
        for data in self._result.data:
            self.__build_message(data)

    def __build_message(self, data: BuddyMessageDataBase) -> None:
        self.sending_buffer += f"\\bm\\{BuddyMessageType.BM_REQUEST}"
        self.sending_buffer += f"\\f\\{data.from_profile_id}"
        date = int(data.date.timestamp())
        self.sending_buffer += f"\\date\\{date}"
        self._build_extra(data)
        self.sending_buffer += "\\final\\"

    def _build_extra(self, data: BuddyMessageDataBase) -> None:
        """
        build extra data here
        """
        pass


@final
class BuddyMessageFriendAddResponse(BuddyMessageResponseBase):
    _result: BuddyMessageFriendAddResult

    def __init__(self, result: BuddyMessageFriendAddResult) -> None:
        assert isinstance(result, BuddyMessageFriendAddResult)
        super().__init__(result)

    def _build_extra(self, data: BuddyMessageDataBase) -> None:
        assert isinstance(data, BuddyMessageFriendAddResult.BuddyMessageFriendAddData)
        self.sending_buffer += f"\\msg\\{data.message}|signed|{sign(data.signature)}"


@final
class BuddyMessageResponse(BuddyMessageResponseBase):
    _result: BuddyMessageResult

    def __init__(self, result: BuddyMessageResult) -> None:
        assert isinstance(result, BuddyMessageResult)
        super().__init__(result)

    def _build_extra(self, data: BuddyMessageDataBase) -> None:
        assert isinstance(data, BuddyMessageResult.BuddyMessageData)
        self.sending_buffer += f"\\message\\{data.message}"


@final
class BuddyMessageUTMResponse(BuddyMessageResponseBase):
    _result: BuddyMessageUTMResult

    def __init__(self, result: BuddyMessageUTMResult) -> None:
        assert isinstance(result, BuddyMessageUTMResult)
        super().__init__(result)

    def _build_extra(self, data: BuddyMessageDataBase) -> None:
        assert isinstance(data, BuddyMessageUTMResult.BuddyMessageUTMData)
        self.sending_buffer += f"\\message\\{data.message}"


@final
class BuddyMessageRevokeResponse(BuddyMessageResponseBase):
    _result: BuddyMessageRevokResult

    def __init__(self, result: BuddyMessageRevokResult) -> None:
        assert isinstance(result, BuddyMessageRevokResult)
        super().__init__(result)


@final
class BuddyMessageAuthResponse(BuddyMessageResponseBase):
    _result: BuddyMessageAuthResult

    def __init__(self, result: BuddyMessageAuthResult) -> None:
        assert isinstance(result, BuddyMessageAuthResult)
        super().__init__(result)


class StatusInfoResponse(ResponseBase):
    _result: StatusInfoResult

    def __init__(self, result: StatusInfoResult) -> None:

        assert isinstance(result, StatusInfoResult)
        super().__init__(result)

    def build(self) -> None:
        # \bsi\\state\\profile\\bip\\bport\\hostip\\hprivip\\qport\\hport\\sessflags\\rstatus\\gameType\\gameVnt\\gameMn\\product\\qmodeflags\
        self.sending_buffer = (
            f"\\bsi\\state\\{self._result.status_state}\\"
            f"profile\\{self._result.profile_id}\\bip\\{self._result.buddy_ip}\\"
            f"hostIp\\{self._result.host_ip}\\hprivIp\\{self._result.host_private_ip}\\"
            f"qport\\{self._result.query_report_port}\\hport\\{self._result.host_port}\\"
            f"sessflags\\{self._result.session_flags}\\rstatus\\{self._result.rich_status}\\"
            f"gameType\\{self._result.game_type}\\gameVnt\\{self._result.game_variant}\\"
            f"gameMn\\{self._result.game_map_name}\\product\\{self._result.product_id}\\"
            f"qmodeflags\\{self._result.quiet_mode_flags}\\final\\"
        )


# region Profile


class GetProfileResponse(ResponseBase):
    _result: GetProfileResult
    _request: GetProfileRequest

    def __init__(self, result: GetProfileResult) -> None:

        assert isinstance(result, GetProfileResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = (
            f"\\pi\\profileid\\{self._result.user_profile.profile_id}"
            + f"\\nick\\{self._result.user_profile.nick}"
            + f"\\uniquenick\\{self._result.user_profile.unique_nick}"
            + f"\\email\\{self._result.user_profile.email}"
        )
        for key, value in self._result.user_profile.extra_infos.items():
            self.sending_buffer += f"\\{key}\\{value}"

        self.sending_buffer += (
            f"\\sig\\+{generate_random_string(10, StringType.HEX)}"
            + f"\\id\\{self._result.operation_id}\\final\\"
        )


class NewProfileResponse(ResponseBase):
    _request: NewProfileRequest
    _result: NewProfileResult

    def __init__(self, result: NewProfileResult) -> None:
        assert isinstance(result, NewProfileResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f"\\npr\\\\profileid\\{self._result.profile_id}\\id\\{self._result.operation_id}\\final\\"


class RegisterCDKeyResponse(ResponseBase):
    _result: RegisterCDKeyResult

    def __init__(self, result: RegisterCDKeyResult) -> None:
        assert isinstance(result, RegisterCDKeyResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f"\\rc\\\\id\\{self._result.operation_id}\\final\\"


class RegisterNickResponse(ResponseBase):
    _result: RegisterNickResult

    def __init__(self, result: RegisterNickResult) -> None:
        assert isinstance(result, RegisterNickResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f"\\rn\\\\id\\{self._result.operation_id}\\final\\"


ERROR_CODES = {
    "unauthorized": 4,
    "revoke_invalid": 0xF00,
    "revoke_failed": 0xF01,
    "delete_invalid": 0xC00,
    "delete_failed": 0xC01,
    "invalid_user": 0x501,
    "invalid_profile": 0x401,
    "remove_failed": 0xB01,
    "unavailable": 0x901,
    "invalid_message": 0x900,
    "delivery_failed": 0x903,
    "block_failed": 0x1201,
    "unblock_failed": 0x1301,
}


class SocialErrorResponse(ResponseBase):
    _result: SocialResult

    def __init__(self, result: SocialResult) -> None:
        assert isinstance(result, SocialResult)
        super().__init__(result)

    def build(self) -> None:
        result = self._result
        self.sending_buffer = f"\\error\\\\err\\{ERROR_CODES[result.error or 'unauthorized']}\\id\\{result.operation_id}\\final\\"


class DeleteProfileResponse(ResponseBase):
    _result: DeleteProfileResult

    def __init__(self, result: DeleteProfileResult) -> None:
        assert isinstance(result, DeleteProfileResult)
        super().__init__(result)

    def build(self) -> None:
        result = self._result
        self.sending_buffer = f"\\dpr\\1\\id\\{result.reply_id}\\final\\"


class SocialNotificationResponse(ResponseBase):
    _result: SocialNotificationResult

    def __init__(self, result: SocialNotificationResult) -> None:
        assert isinstance(result, SocialNotificationResult)
        super().__init__(result)

    def build(self) -> None:
        result = self._result
        message = result.message
        if isinstance(result, BuddyEvent):
            if result.signature is not None:
                message = f"{result.message}|signed|{sign(result.signature)}"
            elif result.state is not None:
                message = (
                    f"|s|{int(result.state)}|ss|{result.message}|ls|{result.location}"
                )
        if result.status:
            fields = {"bsi": "", "profile": result.sender_id, **result.status}
        else:
            fields = {
                "bm": result.kind,
                "f": result.sender_id,
                "date": result.timestamp,
                "msg": message,
            }
        self.sending_buffer = (
            "".join(f"\\{key}\\{value}" for key, value in fields.items()) + "\\final\\"
        )
