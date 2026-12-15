import core.contracts.presence_connection_manager.requests as shared
import frontends.gamespy.protocols.presence_search_player.contracts.requests as psp
from core.contracts.presence_connection_manager.requests import (
    SDK_MAPPING as SDK_MAPPING,
)
from core.contracts.presence_connection_manager.requests import ExtraInfo as ExtraInfo
from frontends.gamespy.protocols.presence_connection_manager.abstractions.contracts import (
    RequestBase,
)
from frontends.gamespy.protocols.presence_connection_manager.aggregates.enums import (
    LoginType,
)
from frontends.gamespy.protocols.presence_search_player.aggregates.exceptions import (
    GPParseException,
)


class KeepAliveRequest(shared.KeepAliveRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "KeepAliveRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = KeepAliveRequest(**data_dict)
        return data


class SdkRevisionRequest(shared.SdkRevisionRequest, RequestBase):
    pass


class LoginRequest(shared.LoginRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "LoginRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        other_data = LoginRequest.parse_other_data(data)
        data_dict["user_challenge"] = data.request_dict["challenge"]
        data_dict["response"] = data.request_dict["response"]
        if "authtoken" in data.request_dict:
            if any(key in data.request_dict for key in ("uniquenick", "user", "lt")):
                raise GPParseException("Ambiguous login method")
            data_dict["type"] = LoginType.AUTH_TOKEN
            data_dict["auth_token"] = data.request_dict["authtoken"]
            data_dict["user_data"] = data_dict["auth_token"]
            data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
            return LoginRequest(**other_data, **data_dict)
        if "uniquenick" in data.request_dict and "namespaceid" in data.request_dict:
            data_dict["namespace_id"] = data.request_dict["namespaceid"]
            data_dict["type"] = LoginType.UNIQUENICK_NAMESPACE_ID
            data_dict["unique_nick"] = data.request_dict["uniquenick"]
            data_dict["user_data"] = data_dict["unique_nick"]
            data = LoginRequest(**other_data, **data_dict)
            return data
        elif "user" in data.request_dict:
            data_dict["type"] = LoginType.NICK_EMAIL
            data_dict["nick"], data_dict["email"] = LoginRequest.gs_process_nick_email(
                data.request_dict
            )
            data_dict["user_data"] = data.request_dict["user"]
            data_dict["namespace_id"] = data.request_dict["namespaceid"]
            data = LoginRequest(**other_data, **data_dict)
            return data
        else:
            raise GPParseException("Unknown login method detected.")

    @staticmethod
    def gs_process_nick_email(request_dict: dict) -> tuple[str, str]:
        user_data: str = request_dict["user"]
        pos = user_data.index("@")
        if pos == -1 or pos < 1 or (pos + 1) >= len(user_data):
            raise GPParseException("user format is incorrect")
        nick = user_data[:pos]
        email = user_data[pos + 1 :]
        return nick, email

    @staticmethod
    def parse_other_data(data: RequestBase):
        request_dict = data.request_dict
        other_data = {}

        userid = request_dict.get("userid")
        if userid is not None:
            other_data["user_id"] = userid

        profileid = request_dict.get("profileid")
        if profileid is not None:
            other_data["profile_id"] = profileid

        partnerid = request_dict.get("partnerid", 0)
        other_data["partner_id"] = partnerid

        sdkrevision = request_dict.get("sdkrevision")
        if sdkrevision is not None:
            sdk_revision_type = int(sdkrevision)
            sdk_revision_list = []

            for item in SDK_MAPPING:
                if item & sdk_revision_type:
                    sdk_revision_list.append(item)

            other_data["sdk_revision"] = sdk_revision_list

        gamename = request_dict.get("gamename")
        if gamename is not None:
            other_data["game_name"] = gamename

        port = request_dict.get("port")
        if port is not None:
            other_data["game_port"] = int(port)

        productid = request_dict.get("productid")
        if productid is not None:
            other_data["product_id"] = int(productid)

        firewall = request_dict.get("firewall")
        if firewall is not None:
            other_data["firewall"] = bool(firewall)

        quiet = request_dict.get("quiet", 0)
        if quiet is not None:
            other_data["quiet_mode_flags"] = int(quiet)

        return other_data


class LogoutRequest(shared.LogoutRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "LogoutRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = LogoutRequest(**data_dict)
        return data


class NewUserRequest(shared.NewUserRequest, psp.NewUserRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "NewUserRequest":
        data = psp.NewUserRequest.gs_parse(raw_request)
        data = NewUserRequest(**data.model_dump())
        return data


class BuddyRequestBase(shared.BuddyRequestBase, RequestBase):
    pass


class BuddyListRetriveRequest(shared.BuddyListRetriveRequest, BuddyRequestBase):
    pass


class BlockListRetriveRequest(shared.BlockListRetriveRequest, BuddyRequestBase):
    pass


class BuddyMessageFriendAddRequest(
    shared.BuddyMessageFriendAddRequest, BuddyRequestBase
):
    __doc__ = shared.BuddyMessageFriendAddRequest.__doc__

    pass


class BuddyMessageRequest(shared.BuddyMessageRequest, BuddyRequestBase):
    __doc__ = shared.BuddyMessageRequest.__doc__

    pass


class AuthAddBuddyRequest(shared.AuthAddBuddyRequest, RequestBase):
    __doc__ = shared.AuthAddBuddyRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: str) -> "AuthAddBuddyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["receiver_profile_id"] = int(data.request_dict["fromprofileid"])
        data_dict["sig"] = data.request_dict["sig"]
        data_dict["auto_sync"] = bool(data.request_dict.get("autoSync"))
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = AuthAddBuddyRequest(**data_dict)
        return data


class AddBuddyRequest(shared.AddBuddyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "AddBuddyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["target_profile_id"] = data.request_dict["newprofileid"]
        data_dict["reason"] = data.request_dict["reason"]
        data_dict["signature"] = data.request_dict.get("syncrequested")
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = AddBuddyRequest(**data_dict)
        return data


class DelBuddyRequest(shared.DelBuddyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "DelBuddyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["target_profile_id"] = data.request_dict["delprofileid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = DelBuddyRequest(**data_dict)
        return data


class InviteToRequest(shared.InviteToRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "InviteToRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["product_id"] = data.request_dict["productid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = InviteToRequest(**data_dict)
        return data


class StatusInfoRequest(shared.StatusInfoRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "StatusInfoRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["status_state"] = data.request_dict["state"]
        data_dict["host_ip"] = data.request_dict["hostip"]
        data_dict["host_private_ip"] = data.request_dict["hprivip"]
        data_dict["query_report_port"] = data.request_dict["qport"]
        data_dict["host_port"] = data.request_dict["hport"]
        data_dict["session_flags"] = data.request_dict["sessflags"]

        data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
        data_dict["rich_status"] = data.request_dict["rechstatus"]
        data_dict["game_type"] = data.request_dict["gametype"]
        data_dict["game_variant"] = data.request_dict["gamevariant"]
        data_dict["game_map_name"] = data.request_dict["gamemapname"]

        data = StatusInfoRequest(**data_dict)
        return data


class BuddyStatusRetrieveRequest(shared.BuddyStatusRetrieveRequest, RequestBase):
    pass


class StatusRequest(shared.StatusRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "StatusRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data_dict["location_string"] = data.request_dict["locstring"]
        data_dict["status_string"] = data.request_dict["statstring"]
        data_dict["current_status"] = data.request_dict["status"]
        data = StatusRequest(**data_dict)
        return data


class AddBlockRequest(shared.AddBlockRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "AddBlockRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["target_profile_id"] = data.request_dict["profileid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = AddBlockRequest(**data_dict)
        return data


class RemoveBlockRequest(shared.RemoveBlockRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "RemoveBlockRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["target_profile_id"] = data.request_dict["profileid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]

        data = RemoveBlockRequest(**data_dict)
        return data


class GetProfileRequest(shared.GetProfileRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "GetProfileRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["profile_id"] = data.request_dict["profileid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = GetProfileRequest(**data_dict)
        return data


class NewProfileRequest(shared.NewProfileRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "NewProfileRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data_dict["old_nick"] = data.request_dict.get("oldnick")
        is_replace = False
        if data_dict["old_nick"] is not None:
            is_replace = True
        data_dict["new_nick"] = data.request_dict["nick"]
        data = NewProfileRequest(
            **data_dict,
            is_replace=is_replace,
        )
        return data


class RegisterCDKeyRequest(shared.RegisterCDKeyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "RegisterCDKeyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data_dict["cdkey_enc"] = data.request_dict["cdkeyenc"]
        data = RegisterCDKeyRequest(**data_dict)
        return data


class RegisterNickRequest(shared.RegisterNickRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "RegisterNickRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data_dict["unique_nick"] = data.request_dict["uniquenick"]
        data_dict["partner_id"] = data.request_dict["partnerid"]
        data = RegisterNickRequest(**data_dict)
        return data


class UpdateProfileRequest(shared.UpdateProfileRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "UpdateProfileRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data_dict["partner_id"] = data.request_dict["partnerid"]
        extra_info = ExtraInfo.model_validate(data.request_dict)
        data = UpdateProfileRequest(
            **data_dict,
            extra_infos=extra_info,
        )
        return data


class UpdateUserInfoRequest(shared.UpdateUserInfoRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> RequestBase:
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        extra_info = ExtraInfo.model_validate(data.request_dict)
        data = UpdateUserInfoRequest(**data_dict, extra_infos=extra_info)
        return data


class AuthRequest(shared.AuthRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "AuthRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["nick"] = data.request_dict["nick"]
        data_dict["sig"] = data.request_dict["sig"]
        data = AuthRequest(**data_dict)
        return data
