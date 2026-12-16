import re

import core.contracts.chat.requests as fnt
from frontends.gamespy.library.network.http_data import HttpData

INVALID_CHARS = fnt.INVALID_CHARS
from frontends.gamespy.library.extentions.string_extentions import (
    convert_keystr_to_list,
    convert_kvstring_to_dictionary,
)
from frontends.gamespy.protocols.chat.abstractions.contracts import RequestBase
from frontends.gamespy.protocols.chat.abstractions.handler import (
    ChannelMessageRequestBase,
    ChannelRequestBase,
)
from frontends.gamespy.protocols.chat.aggregates.enums import (
    GetKeyRequestType,
    LoginRequestType,
    ModeName,
    ModeOperation,
    ModeRequestType,
    TopicRequestType,
    WhoRequestType,
)
from frontends.gamespy.protocols.chat.aggregates.exceptions import (
    ChatException,
    MoreParametersException,
)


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
        base = RequestBase.gs_parse(raw_request)
        args = base.irc.params.copy()
        if base.irc.trailing:
            args.append(base.irc.trailing)
        if len(args) != 2:
            raise ChatException("INVITE requires a nick and a channel")
        nick, channel = args
        if nick.startswith("#"):
            channel, nick = nick, channel
        return InviteRequest(**base.model_dump(), channel_name=channel, nick_name=nick)


class ListRequest(fnt.ListRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "ListRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        options = data.irc.params.copy()
        if data.irc.trailing:
            options.append(data.irc.trailing)
        limit = None
        if data.irc.command == "LISTLIMIT":
            if not options or not options[0].isdecimal() or len(options[0]) > 20:
                raise MoreParametersException(
                    "Expected a non-negative limit", "LISTLIMIT"
                )
            limit = int(options.pop(0))
        return ListRequest(
            **data.model_dump(),
            filter=next((part for part in options if part.lower() != "k"), "*"),
            include_channel_keys=any(part.lower() == "k" for part in options),
            max_number_of_channels=limit,
        )


class ListLimitRequest(fnt.ListLimitRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "ListLimitRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        return ListLimitRequest.model_validate(
            ListRequest.gs_parse(raw_request).model_dump()
        )


class LoginPreAuthRequest(fnt.LoginPreAuthRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "LoginPreAuthRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        base = RequestBase.gs_parse(raw_request)
        if len(base.irc.params) < 2:
            raise ChatException("Missing LOGINPREAUTH parameters")
        return LoginPreAuthRequest(
            **base.model_dump(),
            auth_token=base.irc.params[0],
            partner_challenge=base.irc.params[1],
        )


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


class NickRequest(fnt.NickRequest, RequestBase):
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
        return NickRequest(**data_dict)


class PingRequest(fnt.PingRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "PingRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        data = PingRequest(**data.model_dump())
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
        data_dict["cdkey"] = data.irc.params[2]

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
        data = UserIPRequest(**data.model_dump())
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


class GetChannelKeyRequest(fnt.GetChannelKeyRequest, ChannelRequestBase):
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


class GetCKeyRequest(fnt.GetCKeyRequest, ChannelRequestBase):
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


class GetUdpRelayRequest(fnt.GetUdpRelayRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "GetUdpRelayRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        return GetUdpRelayRequest(
            **ChannelRequestBase.gs_parse(raw_request).model_dump()
        )


class JoinRequest(fnt.JoinRequest, ChannelRequestBase):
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


class KickRequest(fnt.KickRequest, ChannelRequestBase):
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
        return KickRequest(
            **data.model_dump(),
            channel_name=data.irc.params[0],
            kickee_nick_name=data.irc.params[1],
            reason=reason,
        )


class ModeRequest(fnt.ModeRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "ModeRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        mode_flags = []
        if len(data.irc.params) == 1:
            data_dict["request_type"] = ModeRequestType.GET_CHANNEL_MODES
            data = ModeRequest(**data_dict, mode_flags=[])
        elif len(data.irc.params) == 2 or len(data.irc.params) == 3:
            params = data.irc.params
            mode_flag_str = params[1]
            data_dict.update(
                request_type=ModeRequestType.SET_CHANNEL_MODES,
            )
            mode_flags_raw = [
                (flag[0], flag[1:])
                for flag in re.split(r"(?=[+-])", mode_flag_str)
                if flag.strip()
            ]

            for operation, flag_name in mode_flags_raw:
                # The SDK formats "%co" and "%cv" with the sign as %c.
                # Older frontend contracts use "co" and "cv" for those modes.
                flag_name = {"o": "co", "v": "cv"}.get(flag_name, flag_name)
                mode_flags.append((ModeOperation(operation), ModeName(flag_name)))

            for operation, flag_name in mode_flags:
                match flag_name:
                    case ModeName.CHANNEL_USER_LIMITS if operation == ModeOperation.SET:
                        data_dict["limit_number"] = params[2]
                    case ModeName.BAN_ON_USER if len(params) == 3:
                        data_dict["nick_name"] = params[2]
                    case ModeName.CHANNEL_OPERATOR | ModeName.USER_VOICE_PERMISSION:
                        if len(params) < 3:
                            raise MoreParametersException(
                                "Not enough parameters", "MODE"
                            )
                        data_dict["nick_name"] = params[2]
            data_dict["mode_flags"] = mode_flags
            data = ModeRequest(**data_dict)
        else:
            raise ChatException("The number of IRC parameters are incorrect.")
        return data


class NamesRequest(fnt.NamesRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "NamesRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data = NamesRequest(**data.model_dump())
        return data


class PartRequest(fnt.PartRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "PartRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["reason"] = data.irc.trailing
        data = PartRequest(**data_dict)
        return data


class SetChannelKeyRequest(fnt.SetChannelKeyRequest, ChannelRequestBase):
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


class SetCKeyRequest(fnt.SetCKeyRequest, ChannelRequestBase):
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


class SetGroupRequest(fnt.SetGroupRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "SetGroupRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["group_name"] = data.irc.params[0]
        data = SetGroupRequest(**data_dict)
        return data


class TopicRequest(fnt.TopicRequest, ChannelRequestBase):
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


class AtmRequest(fnt.AtmRequest, ChannelMessageRequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "AtmRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data = AtmRequest(**data.model_dump())
        return data


class NoticeRequest(fnt.NoticeRequest, ChannelMessageRequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "NoticeRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data = NoticeRequest(**data.model_dump())
        return data


class PrivateRequest(fnt.PrivateRequest, ChannelMessageRequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "PrivateRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data = PrivateRequest(**data.model_dump())
        return data


class UtmRequest(fnt.UtmRequest, ChannelMessageRequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "UtmRequest":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data = UtmRequest(**data.model_dump())
        return data
