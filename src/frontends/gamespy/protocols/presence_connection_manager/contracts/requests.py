from pydantic import Field, PrivateAttr

import core.contracts.presence_connection_manager.requests as fnt
from frontends.gamespy.library.extentions.password_encoder import process_password
from frontends.gamespy.library.extentions.registration import registration_fields

from ..abstractions.contracts import (
    RequestBase,
)
from ..aggregates.enums import (
    CommandName,
    LoginType,
    PublicMasks,
    SdkRevisionType,
)
from ..aggregates.exceptions import (
    GPParseException,
)

SDK_MAPPING: list[SdkRevisionType] = [
    SdkRevisionType.GPINEW_AUTH_NOTIFICATION,
    SdkRevisionType.GPINEW_REVOKE_NOTIFICATION,
    SdkRevisionType.GPINEW_STATUS_NOTIFICATION,
    SdkRevisionType.GPINEW_LIST_RETRIEVAL_ON_LOGIN,
    SdkRevisionType.GPIREMOTE_AUTH_IDS_NOTIFICATION,
    SdkRevisionType.GPINEW_CD_KEY_REGISTRATION,
]
ExtraInfo = fnt.ExtraInfo


class KeepAliveRequest(fnt.KeepAliveRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "KeepAliveRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = KeepAliveRequest(**data_dict)
        return data


class SdkRevisionRequest(fnt.SdkRevisionRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "SdkRevisionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["profile_id"] = data.request_dict["profileid"]
        data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
        data_dict["user_id"] = data.request_dict["userid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        revision = int(data.request_dict["sdkrevision"])
        data_dict["sdk_revision"] = [item for item in SDK_MAPPING if item & revision]
        data = SdkRevisionRequest(**data_dict)
        return data


class LoginRequest(fnt.LoginRequest, RequestBase):
    sdk_revision: list[SdkRevisionType] = Field(
        default_factory=lambda: [SdkRevisionType.UNKNOWN], exclude=True
    )

    def model_post_init(self, context: object) -> None:
        super().model_post_init(context)
        if self.type == LoginType.AUTH_TOKEN and (
            not self.auth_token or self.user_data != self.auth_token
        ):
            raise ValueError("invalid authentication token")
        if self.type == LoginType.NICK_EMAIL and (
            self.nick is None or self.email is None or self.namespace_id is None
        ):
            raise ValueError("nick or email is missing")
        if self.type == LoginType.UNIQUENICK_NAMESPACE_ID and (
            self.unique_nick is None or self.namespace_id is None
        ):
            raise ValueError("uniquenick or namespace is missing")

    _local_proof: str = PrivateAttr(default="")

    @staticmethod
    def gs_parse(raw_request: str) -> "LoginRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict.update(LoginRequest.parse_other_data(data))
        data_dict["user_challenge"] = data.request_dict["challenge"]
        data_dict["response"] = data.request_dict["response"]
        if "authtoken" in data.request_dict:
            if any(key in data.request_dict for key in ("uniquenick", "user", "lt")):
                raise GPParseException("Ambiguous login method")
            data_dict["type"] = LoginType.AUTH_TOKEN
            data_dict["auth_token"] = data.request_dict["authtoken"]
            data_dict["user_data"] = data_dict["auth_token"]
            data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
            data = LoginRequest(**data_dict)
            return data
        if "uniquenick" in data.request_dict and "namespaceid" in data.request_dict:
            data_dict["namespace_id"] = data.request_dict["namespaceid"]
            data_dict["type"] = LoginType.UNIQUENICK_NAMESPACE_ID
            data_dict["unique_nick"] = data.request_dict["uniquenick"]
            data_dict["user_data"] = data_dict["unique_nick"]
            data = LoginRequest(**data_dict)
            return data
        elif "user" in data.request_dict:
            data_dict["type"] = LoginType.NICK_EMAIL
            data_dict["nick"], data_dict["email"] = LoginRequest.gs_process_nick_email(
                data.request_dict
            )
            data_dict["user_data"] = data.request_dict["user"]
            data_dict["namespace_id"] = data.request_dict["namespaceid"]
            data = LoginRequest(**data_dict)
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


class LogoutRequest(fnt.LogoutRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "LogoutRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = LogoutRequest(**data_dict)
        return data


class NewUserRequest(fnt.NewUserRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "NewUserRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
        data_dict.update(registration_fields(data.request_dict))
        data = NewUserRequest(**data_dict)
        return data


class BuddyRequestBase(fnt.BuddyRequestBase, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "BuddyRequestBase":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["profile_id"] = data.request_dict["profileid"]
        data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
        data = BuddyRequestBase(**data_dict)
        return data


class BuddyListRetriveRequest(fnt.BuddyListRetriveRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "BuddyListRetriveRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["profile_id"] = data.request_dict["profileid"]
        data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
        data = BuddyListRetriveRequest(**data_dict)
        return data


class BlockListRetriveRequest(fnt.BlockListRetriveRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "BlockListRetriveRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["profile_id"] = data.request_dict["profileid"]
        data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
        data = BlockListRetriveRequest(**data_dict)
        return data


class BuddyMessageFriendAddRequest(fnt.BuddyMessageFriendAddRequest, RequestBase):
    __doc__ = fnt.BuddyMessageFriendAddRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: str) -> "BuddyMessageFriendAddRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["profile_id"] = data.request_dict["profileid"]
        data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
        data = BuddyMessageFriendAddRequest(**data_dict)
        return data


class BuddyMessageRequest(fnt.BuddyMessageRequest, RequestBase):
    __doc__ = fnt.BuddyMessageRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: str) -> "BuddyMessageRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["profile_id"] = data.request_dict["profileid"]
        data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
        data = BuddyMessageRequest(**data_dict)
        return data


class AuthAddBuddyRequest(fnt.AuthAddBuddyRequest, RequestBase):
    __doc__ = fnt.AuthAddBuddyRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: str) -> "AuthAddBuddyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["receiver_profile_id"] = int(data.request_dict["fromprofileid"])
        from frontends.verification.buddy import resolve

        data_dict["sig"] = resolve(data.request_dict["sig"])
        data_dict["auto_sync"] = bool(data.request_dict.get("autoSync"))
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = AuthAddBuddyRequest(**data_dict)
        return data


class AddBuddyRequest(fnt.AddBuddyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "AddBuddyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["target_profile_id"] = data.request_dict["newprofileid"]
        reason = data.request_dict["reason"]
        data_dict["reason"] = (
            "".join(
                ch if ch.isprintable() and ch not in "|\\" else " " for ch in reason
            )
            .encode()[:1024]
            .decode(errors="ignore")
        )
        data_dict["signature"] = data.request_dict.get("syncrequested")
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = AddBuddyRequest(**data_dict)
        return data


class DelBuddyRequest(fnt.DelBuddyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "DelBuddyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["target_profile_id"] = data.request_dict["delprofileid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = DelBuddyRequest(**data_dict)
        return data


class InviteToRequest(fnt.InviteToRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "InviteToRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["product_id"] = data.request_dict["productid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = InviteToRequest(**data_dict)
        return data


class StatusInfoRequest(fnt.StatusInfoRequest, RequestBase):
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


class BuddyStatusRetrieveRequest(fnt.BuddyStatusRetrieveRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "BuddyStatusRetrieveRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["profile_id"] = data.request_dict["profileid"]
        data_dict["namespace_id"] = data.request_dict.get("namespaceid", 0)
        data = BuddyStatusRetrieveRequest(**data_dict)
        return data


class StatusRequest(fnt.StatusRequest, RequestBase):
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


class AddBlockRequest(fnt.AddBlockRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "AddBlockRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["target_profile_id"] = data.request_dict["profileid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = AddBlockRequest(**data_dict)
        return data


class RemoveBlockRequest(fnt.RemoveBlockRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "RemoveBlockRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["target_profile_id"] = data.request_dict["profileid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]

        data = RemoveBlockRequest(**data_dict)
        return data


class GetProfileRequest(fnt.GetProfileRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "GetProfileRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["profile_id"] = data.request_dict["profileid"]
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data = GetProfileRequest(**data_dict)
        return data


class NewProfileRequest(fnt.NewProfileRequest, RequestBase):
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


class RegisterCDKeyRequest(fnt.RegisterCDKeyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "RegisterCDKeyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data_dict["cdkey_enc"] = data.request_dict["cdkeyenc"]
        data = RegisterCDKeyRequest(**data_dict)
        return data


class RegisterNickRequest(fnt.RegisterNickRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "RegisterNickRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data_dict["unique_nick"] = data.request_dict["uniquenick"]
        data_dict["partner_id"] = data.request_dict["partnerid"]
        data = RegisterNickRequest(**data_dict)
        return data


class UpdateProfileRequest(fnt.UpdateProfileRequest, RequestBase):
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


class UpdateUserInfoRequest(fnt.UpdateUserInfoRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "UpdateUserInfoRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        extra_info = ExtraInfo.model_validate(data.request_dict)
        data = UpdateUserInfoRequest(**data_dict, extra_infos=extra_info)
        return data


class AuthRequest(fnt.AuthRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "AuthRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["nick"] = data.request_dict["nick"]
        data_dict["sig"] = data.request_dict["sig"]
        data = AuthRequest(**data_dict)
        return data


class SocialRequest(fnt.SocialRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "SocialRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        if data.command_name == CommandName.UPDATEUI and (
            "passwordenc" in data.request_dict or "password" in data.request_dict
        ):
            fields = data_dict["request_dict"]
            data_dict["password_hash"] = process_password(fields)
            data_dict["raw_request"] = ""
            fields.pop("password", None)
            fields.pop("passwordenc", None)
        fields = data_dict["request_dict"]
        if data.command_name == CommandName.QUIET:
            try:
                flags = int(fields.pop("quiet", 0) or 0)
            except ValueError:
                flags = 0
            data_dict["quiet_flags"] = (
                flags & 0xFFFFFFFF if -1 <= flags <= 0xFFFFFFFF else 0
            )
        if data.command_name == CommandName.INVITETO:
            products = fields.pop("products", fields.pop("productid", ""))
            data_dict["products"] = [
                int(i)
                for i in products.split(",")
                if i.strip().isascii() and i.strip().isdigit()
            ]
        cmd = data.command_name
        if cmd == CommandName.REVOKE:
            target = fields.get("profileid", "")
            data_dict["target_id"] = (
                int(target)
                if target.isascii()
                and target.isdigit()
                and len(target) <= 10
                and int(target) <= 2147483647
                else 0
            )
        elif cmd == CommandName.DELPROFILE and "namespaceid" in fields:
            data_dict["selected_namespace"] = int(fields["namespaceid"])
        elif cmd in (CommandName.UPDATEPRO, CommandName.UPDATEUI):
            changes = fnt.ExtraInfo.model_validate(
                {
                    k: v
                    for k, v in fields.items()
                    if k in fnt.ExtraInfo.model_fields
                    and v != ""
                    and k not in ("adminrights", "subscription")
                }
            )
            data_dict["changes"] = changes.model_dump(exclude_unset=True)
            if changes.publicmask is not None:
                data_dict["friends_visible"] = bool(
                    changes.publicmask & PublicMasks.FRIENDS
                )
            if cmd == CommandName.UPDATEUI:
                if "email" in fields:
                    data_dict["email"] = fields["email"].strip()
                data_dict["hardware"] = {
                    k: int(fields[k])
                    for k in (
                        "cpuspeed",
                        "connectionid",
                        "connectionspeed",
                        "hasnetwork",
                    )
                    if k in fields
                }
            else:
                if "nick" in fields:
                    data_dict["nick"] = fields["nick"].strip()
                data_dict["unique"] = fields.get("uniquenick")
        elif cmd == CommandName.DELBUDDY:
            data_dict.update(
                target_id=int(
                    fields.get("delprofileid")
                    or fields.get("profileid")
                    or fields.get("buddyid")
                    or 0
                ),
                target_name=fields.get("uniquenick")
                or fields.get("nick")
                or fields.get("user")
                or "",
            )
        elif cmd == CommandName.STATUSINFO:
            state = fnt.GPStatusCode(int(fields.get("state", 1)))
            status = {
                k: fields.get(k, "0")
                for k in (
                    "bip",
                    "bport",
                    "hostip",
                    "hprivip",
                    "qport",
                    "hport",
                    "sessflags",
                    "qmodeflags",
                )
            }
            status.update(
                state=str(state.value),
                gameType=fields.get("gametype", ""),
                gameVnt=fields.get("gamevariant", ""),
                gameMn=fields.get("gamemapname", ""),
                product=fields.get("productid", fields.get("gameid", "0")),
            )
            data_dict.update(
                state=state,
                status_fields=status,
                status_text=fields.get("richstatus", fields.get("rechstatus")),
            )
        elif cmd in (CommandName.BM, CommandName.PINVITE):
            data_dict.update(
                target_id=int(fields.get("t") or fields.get("profileid") or 0),
                location=fields.get("location", ""),
            )
        data = SocialRequest(**data_dict)
        return data

    @property
    def session_key(self) -> str | None:
        return self.request_dict.get("sesskey")

    @property
    def delete_operation_id(self) -> str:
        return self.request_dict.get("id", "1")
