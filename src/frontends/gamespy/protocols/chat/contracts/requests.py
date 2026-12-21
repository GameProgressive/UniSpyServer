import core.contracts.chat.requests as fnt
from frontends.gamespy.library.network.http_data import HttpData

from pydantic import field_validator
from frontends.gamespy.library.gp_tickets import is_ticket

from frontends.gamespy.library.extentions.string_extentions import (
    convert_keystr_to_list,
    convert_kvstring_to_dictionary,
)

from ..abstractions.contracts import RequestBase
from ..abstractions.handler import (
    ChannelMessageRequestBase,
    ChannelRequestBase,
)
from ..aggregates.enums import (
    CommandName,
    GetKeyRequestType,
    LoginRequestType,
    ModeRequestType,
    TopicRequestType,
    WhoRequestType,
)
from ..aggregates.exceptions import (
    ChatException,
    MoreParametersException,
)


INVALID_CHARS = "#@$%^&()~"


class CdkeyRequest(fnt.CdkeyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "CdkeyRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["cdkey"] = data.irc.params[0]
        data = CdkeyRequest(**data_dict)
        return data


class CryptRequest(fnt.CryptRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "CryptRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        if len(data.irc.params) < 3:
            raise ChatException(
                "The number of IRC params in CRYPT request is incorrect."
            )
        data_dict = data.model_dump()
        data_dict["version_id"] = data.irc.params[1]
        data_dict["gamename"] = data.irc.params[2]

        data = CryptRequest(**data_dict)
        return data


class InviteRequest(fnt.InviteRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "InviteRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        args = data.irc.params.copy()
        if data.irc.trailing:
            args.append(data.irc.trailing)
        if len(args) != 2:
            raise ChatException("INVITE requires a nick and a channel")
        nick, channel = args
        if nick.startswith("#"):
            channel, nick = nick, channel
        data_dict = data.model_dump()
        data_dict["channel_name"] = channel
        data_dict["nick_name"] = nick
        data = InviteRequest(**data_dict)
        return data


def _list_fields(data: RequestBase) -> dict:
    data_dict = {}
    options = data.irc.params.copy()
    if data.irc.trailing:
        options.append(data.irc.trailing)
    limit = None
    if data.irc.command == "LISTLIMIT":
        if not options or not options[0].isdecimal() or len(options[0]) > 20:
            raise MoreParametersException("Expected a non-negative limit", "LISTLIMIT")
        limit = int(options.pop(0))
    data_dict["filter"] = next((part for part in options if part.lower() != "k"), "*")
    data_dict["include_channel_keys"] = any(part.lower() == "k" for part in options)
    data_dict["max_number_of_channels"] = limit
    return data_dict


class ListRequest(fnt.ListRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "ListRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict.update(_list_fields(data))
        data = ListRequest(**data_dict)
        return data


class ListLimitRequest(fnt.ListLimitRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "ListLimitRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict.update(_list_fields(data))
        data = ListLimitRequest(**data_dict)
        return data


class LoginPreAuthRequest(fnt.LoginPreAuthRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "LoginPreAuthRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        if len(data.irc.params) < 2:
            raise ChatException("Missing LOGINPREAUTH parameters")
        data_dict = data.model_dump()
        data_dict["auth_token"] = data.irc.params[0]
        data_dict["auth_kind"] = (
            "gp_ticket" if is_ticket(data.irc.params[0]) else "partner"
        )
        from frontends.verification.login import partner_binding

        data_dict["partner_challenge"] = partner_binding(
            data.irc.params[0], data.irc.params[1]
        )
        data = LoginPreAuthRequest(**data_dict)
        return data


class LoginRequest(fnt.LoginRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "LoginRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["namespace_id"] = int(data.irc.params[0])
        if data.irc.params[1] == "*":
            if data.irc.trailing.count("@") != 2:
                raise ChatException("The profile nick format is incorrect.")
            profile_nick_index = data.irc.trailing.index("@")
            data_dict["use_profile_name"] = data_dict["namespace_id"] == 0
            data_dict["request_type"] = LoginRequestType.NICK_AND_EMAIL_LOGIN
            data_dict["password_hash"] = data.irc.params[2]
            data_dict["nick_name"] = data.irc.trailing[0:profile_nick_index]
            data_dict["email"] = data.irc.trailing[profile_nick_index + 1 :]
            data = LoginRequest(**data_dict)
            return data
        else:
            data_dict["request_type"] = LoginRequestType.UNIQUE_NICK_LOGIN
            data_dict["unique_nick"] = data.irc.params[1]
            data_dict["password_hash"] = data.irc.params[2]
            data = LoginRequest(**data_dict)
            return data


def usable_nickname(name: str) -> bool:
    return (
        bool(name)
        and name != "*"
        and not name.startswith(":")
        and not any(ch.isspace() for ch in name)
    )


class NickRequest(fnt.NickRequest, RequestBase):
    @field_validator("nick_name")
    @classmethod
    def validate_nick_name(cls, value):
        if value == "*":
            return None
        if not usable_nickname(value):
            raise ValueError("Invalid nickname")
        invalid = set(value) & set(INVALID_CHARS)
        if invalid:
            raise ValueError(f"Invalid characters: {', '.join(sorted(invalid))}")
        return value

    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "NickRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        if len(data.irc.params) == 1:
            data_dict["nick_name"] = data.irc.params[0]
        elif data.irc.trailing is not None:
            assert isinstance(data.irc.trailing, str)
            data_dict["nick_name"] = data.irc.trailing
        else:
            raise ChatException("NICK request is invalid.")
        data = NickRequest(**data_dict)
        return data


class PingRequest(fnt.PingRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "PingRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PingRequest(**data_dict)
        return data


class PongRequest(fnt.PongRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "PongRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["echo_msg"] = data.irc.trailing
        data = PongRequest(**data_dict)
        return data


class QuitRequest(fnt.QuitRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "QuitRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["reason"] = data.irc.trailing
        data = QuitRequest(**data_dict)
        return data


class RegisterNickRequest(fnt.RegisterNickRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "RegisterNickRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["namespace_id"] = int(data.irc.params[0])
        data_dict["unique_nick"] = data.irc.params[1]
        data_dict["cdkey"] = data.irc.params[2] if len(data.irc.params) > 2 else ""

        data = RegisterNickRequest(**data_dict)
        return data


class SetKeyRequest(fnt.SetKeyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "SetKeyRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        kvs = convert_kvstring_to_dictionary(data.irc.trailing)
        data_dict = data.model_dump()
        data_dict["key_values"] = kvs
        data = SetKeyRequest(**data_dict)
        return data


class UserIPRequest(fnt.UserIPRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "UserIPRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UserIPRequest(**data_dict)
        return data


class UserRequest(fnt.UserRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "UserRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        if len(data.irc.params) == 3:
            data_dict["user_name"] = data.irc.params[0]
            data_dict["local_ip_address"] = data.irc.params[1]
            data_dict["server_name"] = data.irc.params[2]
            data = UserRequest(**data_dict)
        else:
            data_dict["local_ip_address"] = data.irc.params[0]
            data_dict["server_name"] = data.irc.params[1]
            data = UserRequest(**data_dict)
        return data


class WhoIsRequest(fnt.WhoIsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "WhoIsRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["nick_name"] = data.irc.params[0]
        data = WhoIsRequest(**data_dict)
        return data


class WhoRequest(fnt.WhoRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "WhoRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        if "#" in data.irc.params[0]:
            data_dict["request_type"] = WhoRequestType.GET_CHANNEL_USER_INFO
            data_dict["channel_name"] = data.irc.params[0]
            data_dict["nick_name"] = None
            data = WhoRequest(**data_dict)
        else:
            data_dict["request_type"] = WhoRequestType.GET_USER_INFO
            data_dict["channel_name"] = None
            data_dict["nick_name"] = data.irc.params[0]
            data = WhoRequest(**data_dict)
        return data


class GetKeyRequest(fnt.GetKeyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "GetKeyRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["nick_name"] = data.irc.params[0]
        data_dict["cookie"] = data.irc.params[1]
        data_dict["unknown_cmd_param"] = data.irc.params[2]
        data_dict["is_get_all_user"] = data_dict["nick_name"] == "*"
        data_dict["keys"] = convert_keystr_to_list(data.irc.trailing)
        data = GetKeyRequest(**data_dict)
        return data


class GetChannelKeyRequest(fnt.GetChannelKeyRequest, RequestBase):
    __doc__ = fnt.GetChannelKeyRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "GetChannelKeyRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["cookie"] = data.irc.params[1]
        data_dict["keys"] = data.irc.trailing.strip("\\").rstrip("\0").split("\\")
        data = GetChannelKeyRequest(**data_dict)
        return data


class GetCKeyRequest(fnt.GetCKeyRequest, RequestBase):
    __doc__ = fnt.GetCKeyRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "GetCKeyRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["nick_name"] = data.irc.params[1]
        if data_dict["nick_name"] == "*":
            data_dict["request_type"] = GetKeyRequestType.GET_CHANNEL_ALL_USER_KEY_VALUE
        else:
            data_dict["request_type"] = (
                GetKeyRequestType.GET_CHANNEL_SPECIFIC_USER_KEY_VALUE
            )

        data_dict["cookie"] = data.irc.params[2]
        data_dict["keys"] = data.irc.trailing.strip("\\").rstrip("\0").split("\\")

        data = GetCKeyRequest(**data_dict)
        return data


class GetUdpRelayRequest(fnt.GetUdpRelayRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "GetUdpRelayRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetUdpRelayRequest(**data_dict)
        return data


class JoinRequest(fnt.JoinRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "JoinRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        if len(data.irc.params) >= 2:
            data_dict["password"] = data.irc.params[1]
        data = JoinRequest(**data_dict)
        return data


class KickRequest(fnt.KickRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "KickRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        if len(data.irc.params) not in (2, 3):
            raise MoreParametersException("Not enough parameters", "KICK")
        reason = data.irc.trailing or (
            data.irc.params[2] if len(data.irc.params) == 3 else "Kicked"
        )
        data_dict = data.model_dump()
        data_dict["channel_name"] = data.irc.params[0]
        data_dict["kickee_nick_name"] = data.irc.params[1]
        data_dict["reason"] = reason
        data = KickRequest(**data_dict)
        return data


class ModeRequest(fnt.ModeRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "ModeRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        from .modes import parse_changes

        args = data.irc.params[1:]
        if data.irc.trailing:
            args.append(data.irc.trailing)
        changes = parse_changes(args) if args else []
        kind = (
            ModeRequestType.SET_CHANNEL_MODES
            if changes
            else ModeRequestType.GET_CHANNEL_MODES
        )
        data_dict = data.model_dump()
        data_dict["request_type"] = kind
        data_dict["changes"] = changes
        data = ModeRequest(**data_dict)
        return data


class NamesRequest(fnt.NamesRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "NamesRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = NamesRequest(**data_dict)
        return data


class PartRequest(fnt.PartRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "PartRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["reason"] = data.irc.trailing
        data = PartRequest(**data_dict)
        return data


class SetChannelKeyRequest(fnt.SetChannelKeyRequest, RequestBase):
    __doc__ = fnt.SetChannelKeyRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "SetChannelKeyRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        if data.irc.trailing is None:
            raise ChatException("Channel keys and values are missing.")
        data_dict = data.model_dump()
        # skip first char \\
        data_dict["key_values"] = convert_kvstring_to_dictionary(data.irc.trailing[1:])
        data_dict.update(is_broadcast=False, cookie=None)
        for key in data_dict["key_values"]:
            if "b_" in key:
                data_dict["is_broadcast"] = True
                data_dict["cookie"] = "BCAST"
                break

        data = SetChannelKeyRequest(**data_dict)
        return data


class SetCKeyRequest(fnt.SetCKeyRequest, RequestBase):
    __doc__ = fnt.SetCKeyRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "SetCKeyRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        if data.irc.params is None:
            raise ChatException("The cmdParams from SETCKEY request are missing.")

        if data.irc.trailing is None:
            raise ChatException("The longParam from SETCKEY request is missing.")
        data_dict = data.model_dump()

        data_dict["nick_name"] = data.irc.params[1]
        data_dict["key_values"] = convert_kvstring_to_dictionary(data.irc.trailing[1:])
        data_dict.update(is_broadcast=False, cookie=None)

        for key in data_dict["key_values"]:
            if "b_" in key:
                data_dict["is_broadcast"] = True
                data_dict["cookie"] = "BCAST"
                break
        data = SetCKeyRequest(**data_dict)
        return data


class SetGroupRequest(fnt.SetGroupRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "SetGroupRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["group_name"] = data.irc.params[0]
        data = SetGroupRequest(**data_dict)
        return data


class TopicRequest(fnt.TopicRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "TopicRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        if data.irc.trailing is None:
            data_dict["request_type"] = TopicRequestType.GET_CHANNEL_TOPIC
            data_dict["channel_topic"] = None
        else:
            data_dict["request_type"] = TopicRequestType.SET_CHANNEL_TOPIC
            data_dict["channel_topic"] = data.irc.trailing
        data = TopicRequest(**data_dict)
        return data


class AtmRequest(fnt.AtmRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "AtmRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = AtmRequest(**data_dict)
        return data


class NoticeRequest(fnt.NoticeRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "NoticeRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = NoticeRequest(**data_dict)
        return data


class PrivateRequest(fnt.PrivateRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "PrivateRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PrivateRequest(**data_dict)
        return data


class UtmRequest(fnt.UtmRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "UtmRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UtmRequest(**data_dict)
        return data


CONTROL_ACTIONS = {
    "LUSERS": "count_users",
    "USERHOST": "lookup_user",
    "REGISTERNICK": "register_nick",
    "OPER": "authorize_operator",
    "KILL": "disconnect_user",
    "SETGROUP": "rename_group",
    "SETCHANPROPS": "set_channel_policy",
    "LISTCHANPROPS": "list_channel_policies",
    "DELCHANPROPS": "delete_channel_policy",
    "SETUSERMODE": "set_user_policy",
    "LISTUSERMODES": "list_user_policies",
    "DELUSERMODE": "delete_user_policy",
}


class ControlRequest(fnt.ControlRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "ControlRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        if data.command_name in (CommandName.SETCHANPROPS, CommandName.SETUSERMODE):
            from .modes import parse_properties

            irc = data.irc
            args = irc.params[1:] + ([irc.trailing] if irc.trailing else [])
            data_dict["properties"] = parse_properties(
                " ".join(args), data.command_name == CommandName.SETUSERMODE
            )
            data_dict["irc"]["params"] = irc.params[:1]
            data_dict["irc"]["trailing"] = ""
        if data.command_name is None:
            raise ValueError("Missing control command")
        data_dict["action"] = CONTROL_ACTIONS[data.command_name.value]
        data = ControlRequest(**data_dict)
        return data
