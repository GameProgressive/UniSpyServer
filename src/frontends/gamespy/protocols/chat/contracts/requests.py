import re

import core.contracts.chat.requests as shared
from core.contracts.chat.requests import INVALID_CHARS as INVALID_CHARS
from frontends.gamespy.library.extentions.string_extentions import (
    convert_keystr_to_list,
    convert_kvstring_to_dictionary,
)
from frontends.gamespy.protocols.chat.abstractions.contract import RequestBase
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


class CdkeyRequest(shared.CdkeyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "CdkeyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["cdkey"] = data.irc.params[0]
        data = CdkeyRequest(**data_dict)
        return data


class CryptRequest(shared.CryptRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "CryptRequest":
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


class InviteRequest(shared.InviteRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "InviteRequest":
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


class ListRequest(shared.ListRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "ListRequest":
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


class ListLimitRequest(shared.ListLimitRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "ListLimitRequest":
        return ListLimitRequest.model_validate(
            ListRequest.gs_parse(raw_request).model_dump()
        )


class LoginPreAuthRequest(shared.LoginPreAuthRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "LoginPreAuthRequest":
        base = RequestBase.gs_parse(raw_request)
        if len(base.irc.params) < 2:
            raise ChatException("Missing LOGINPREAUTH parameters")
        return LoginPreAuthRequest(
            **base.model_dump(),
            auth_token=base.irc.params[0],
            partner_challenge=base.irc.params[1],
        )


class LoginRequest(shared.LoginRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "LoginRequest":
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


class NickRequest(shared.NickRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "NickRequest":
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


class PingRequest(shared.PingRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "PingRequest":
        data = RequestBase.gs_parse(raw_request)
        data = PingRequest(**data.model_dump())
        return data


class PongRequest(shared.PongRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "PongRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["echo_msg"] = data.irc.trailing
        data = PongRequest(**data_dict)
        return data


class QuitRequest(shared.QuitRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "QuitRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["reason"] = data.irc.trailing
        data = QuitRequest(**data_dict)
        return data


class RegisterNickRequest(shared.RegisterNickRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "RegisterNickRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["namespace_id"] = int(data.irc.params[0])
        data_dict["unique_nick"] = data.irc.params[1]
        data_dict["cdkey"] = data.irc.params[2]

        data = RegisterNickRequest(**data_dict)
        return data


class SetKeyRequest(shared.SetKeyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "SetKeyRequest":
        data = RequestBase.gs_parse(raw_request)
        kvs = convert_kvstring_to_dictionary(data.irc.trailing)
        data_dict = data.model_dump()
        data_dict["key_values"] = kvs
        data = SetKeyRequest(**data_dict)
        return data


class UserIPRequest(shared.UserIPRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "UserIPRequest":
        data = RequestBase.gs_parse(raw_request)
        data = UserIPRequest(**data.model_dump())
        return data


class UserRequest(shared.UserRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "UserRequest":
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


class WhoIsRequest(shared.WhoIsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "WhoIsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["nick_name"] = data.irc.params[0]
        data = WhoIsRequest(**data_dict)
        return data


class WhoRequest(shared.WhoRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "WhoRequest":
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


class GetKeyRequest(shared.GetKeyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "GetKeyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["nick_name"] = data.irc.params[0]
        data_dict["cookie"] = data.irc.params[1]
        data_dict["unknown_cmd_param"] = data.irc.params[2]
        data_dict["is_get_all_user"] = data_dict["nick_name"] == "*"
        data_dict["keys"] = convert_keystr_to_list(data.irc.trailing)
        data = GetKeyRequest(**data_dict)
        return data


class GetChannelKeyRequest(shared.GetChannelKeyRequest, ChannelRequestBase):
    __doc__ = shared.GetChannelKeyRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: str) -> "GetChannelKeyRequest":
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["cookie"] = data.irc.params[1]
        data_dict["keys"] = data.irc.trailing.strip("\\").rstrip("\0").split("\\")
        data = GetChannelKeyRequest(**data_dict)
        return data


class GetCKeyRequest(shared.GetCKeyRequest, ChannelRequestBase):
    __doc__ = shared.GetCKeyRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: str) -> "GetCKeyRequest":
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


class GetUdpRelayRequest(shared.GetUdpRelayRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "GetUdpRelayRequest":
        return GetUdpRelayRequest(
            **ChannelRequestBase.gs_parse(raw_request).model_dump()
        )


class JoinRequest(shared.JoinRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "JoinRequest":
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        if len(data.irc.params) >= 2:
            data_dict["password"] = data.irc.params[1]
        data = JoinRequest(**data_dict)
        return data


class KickRequest(shared.KickRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "KickRequest":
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


class ModeRequest(shared.ModeRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "ModeRequest":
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


class NamesRequest(shared.NamesRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "NamesRequest":
        data = ChannelRequestBase.gs_parse(raw_request)
        data = NamesRequest(**data.model_dump())
        return data


class PartRequest(shared.PartRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "PartRequest":
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["reason"] = data.irc.trailing
        data = PartRequest(**data_dict)
        return data


class SetChannelKeyRequest(shared.SetChannelKeyRequest, ChannelRequestBase):
    __doc__ = shared.SetChannelKeyRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: str) -> "SetChannelKeyRequest":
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


class SetCKeyRequest(shared.SetCKeyRequest, ChannelRequestBase):
    __doc__ = shared.SetCKeyRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: str) -> "SetCKeyRequest":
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


class SetGroupRequest(shared.SetGroupRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "SetGroupRequest":
        data = ChannelRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["group_name"] = data.irc.params[0]
        data = SetGroupRequest(**data_dict)
        return data


class TopicRequest(shared.TopicRequest, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "TopicRequest":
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


class AtmRequest(shared.AtmRequest, ChannelMessageRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "AtmRequest":
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data = AtmRequest(**data.model_dump())
        return data


class NoticeRequest(shared.NoticeRequest, ChannelMessageRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "NoticeRequest":
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data = NoticeRequest(**data.model_dump())
        return data


class PrivateRequest(shared.PrivateRequest, ChannelMessageRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "PrivateRequest":
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data = PrivateRequest(**data.model_dump())
        return data


class UtmRequest(shared.UtmRequest, ChannelMessageRequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "UtmRequest":
        data = ChannelMessageRequestBase.gs_parse(raw_request)
        data = UtmRequest(**data.model_dump())
        return data
