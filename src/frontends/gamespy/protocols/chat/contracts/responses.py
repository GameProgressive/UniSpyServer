from frontends.gamespy.library.encryption.gs_encryption import CLIENT_KEY, SERVER_KEY

from ..abstractions.contracts import (
    SERVER_DOMAIN,
    ResponseBase,
)
from ..abstractions.handler import ChannelResponseBase
from ..aggregates.enums import (
    ResponseCode,
    WhoRequestType,
)
from .modes import member_prefix, encode_properties
from .results import (
    ControlResult,
    RelayResult,
    CryptResult,
    InvitationResult,
    CdKeyResult,
    AtmResult,
    GetChannelKeyResult,
    GetCKeyResult,
    GetKeyResult,
    JoinResult,
    KickResult,
    ListResult,
    LoginResult,
    ModeResult,
    NamesResult,
    NamesResultData,
    NickResult,
    NoticeResult,
    PartResult,
    PingResult,
    PrivateResult,
    SetChannelKeyResult,
    SetCKeyResult,
    TopicResult,
    UserIPResult,
    UtmResult,
    WhoIsResult,
    WhoResult,
)

# region General


class CdKeyResponse(ResponseBase):
    _result: CdKeyResult

    def __init__(self, result: CdKeyResult) -> None:
        assert isinstance(result, CdKeyResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = (
            f":{SERVER_DOMAIN} {ResponseCode.CDKEY.value} * 1 :Authenticated.\r\n"  # noqa
        )


class CryptResponse(ResponseBase):
    _result: CryptResult

    def __init__(self, result: CryptResult) -> None:
        assert isinstance(result, CryptResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.SECUREKEY.value} * {CLIENT_KEY} {SERVER_KEY}\r\n"  # noqa


class GetKeyResponse(ResponseBase):
    _result: GetKeyResult

    def __init__(self, result: GetKeyResult) -> None:
        assert isinstance(result, GetKeyResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = ""

        for value in self._result.values:
            self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.GETKEY.value} * {self._result.nick_name} {self._result.cookie} {value}\r\n"  # noqa

        self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.ENDGETKEY.value} * {self._result.cookie} * :End Of GETKEY.\r\n"  # noqa


class ListResponse(ResponseBase):
    _result: ListResult

    def __init__(self, result: ListResult) -> None:
        assert isinstance(result, ListResult)
        super().__init__(result)

    def build(self) -> None:
        target = self._result.invoker_nick_name
        lines = [
            f":{SERVER_DOMAIN} {ResponseCode.LISTSTART.value} {target} Channel :Users Name"
        ]
        for info in self._result.channel_info_list:
            topic = info.channel_topic
            if info.channel_keys is not None:
                topic = ChannelResponseBase.build_key_value_str(info.channel_keys)
            lines.append(
                f":{SERVER_DOMAIN} {ResponseCode.LIST.value} {target} "
                f"{info.channel_name} {info.total_channel_user} :{topic}"
            )
        lines.append(
            f":{SERVER_DOMAIN} {ResponseCode.LISTEND.value} {target} :End of /LIST"
        )
        self.sending_buffer = "\r\n".join(lines) + "\r\n"


class LoginResponse(ResponseBase):
    _result: LoginResult

    def __init__(self, result: LoginResult) -> None:
        assert isinstance(result, LoginResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.LOGIN.value} * {self._result.user_id} {self._result.profile_id}\r\n"  # noqa


class NickResponse(ResponseBase):
    _result: NickResult

    def __init__(self, result: NickResult) -> None:
        assert isinstance(result, NickResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.WELCOME.value} {self._result.nick_name} :Welcome to UniSpy!\r\n"  # noqa


class PingResponse(ResponseBase):
    _result: PingResult

    def __init__(self, result: PingResult) -> None:
        assert isinstance(result, PingResult)
        super().__init__(result)

    def build(self) -> None:
        requester_irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.nick_name, self._result.user_name
        )
        self.sending_buffer = f":{requester_irc_prefix} {ResponseCode.PONG.value}\r\n"


class UserIPResponse(ResponseBase):
    _result: UserIPResult

    def __init__(self, result: UserIPResult) -> None:
        assert isinstance(result, UserIPResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.USRIP.value} :@{self._result.remote_ip}\r\n"


class WhoIsResponse(ResponseBase):
    _result: WhoIsResult

    def __init__(self, result: WhoIsResult) -> None:
        assert isinstance(result, WhoIsResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.WHOISUSER.value} {self._result.nick_name} {self._result.user_name} {self._result.user_name} {self._result.public_ip_address} * :{self._result.user_name}\r\n"  # noqa

        if len(self._result.joined_channels) != 0:
            channel_name = ""
            for name in self._result.joined_channels:
                channel_name += f"@{name} "  # noqa

            self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.WHOISCHANNELS.value} {self._result.nick_name} {self._result.user_name} :{channel_name}\r\n"  # noqa

        self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.ENDOFWHOIS.value} {self._result.nick_name} {self._result.user_name} :End of WHOIS list. \r\n"  # noqa


class WhoResponse(ResponseBase):
    _result: WhoResult

    def __init__(self, result: WhoResult) -> None:
        assert isinstance(result, WhoResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = ""
        for info in self._result.infos:
            self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.WHOREPLY.value} * {info.channel_name} {info.user_name} {info.public_ip_addr} * {info.nick_name} H{member_prefix(info.role, info.member_modes)} *\r\n"  # noqa

        if self._result.request_type == WhoRequestType.GET_CHANNEL_USER_INFO:
            # if len(self._result.infos) > 0:
            self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.ENDOFWHO.value} * {self._result.channel_name} * :End of WHO.\r\n"  # noqa
        elif self._result.request_type == WhoRequestType.GET_USER_INFO:
            # if len(self._result.infos) > 0:
            self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.ENDOFWHO.value} * {self._result.nick_name} * :End of WHO.\r\n"  # noqa


# region Channel


class GetChannelKeyResponse(ChannelResponseBase):
    _result: GetChannelKeyResult

    def __init__(self, result: GetChannelKeyResult) -> None:
        assert isinstance(result, GetChannelKeyResult)
        super().__init__(result)

    def build(self) -> None:
        involker_irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.nick_name, self._result.user_name
        )
        self.sending_buffer = f":{involker_irc_prefix} {ResponseCode.GETCHANKEY.value} * {self._result.channel_name} {self._result.cookie} {self._result.key_values}\r\n"


class GetCKeyResponse(ResponseBase):
    _result: GetCKeyResult

    def __init__(self, result: GetCKeyResult) -> None:
        assert isinstance(result, GetCKeyResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = ""
        for info in self._result.infos:
            value_str = ChannelResponseBase.build_value_str(
                self._result.keys, info.key_values
            )
            self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.GETCKEY.value} * {self._result.channel_name} {info.nick_name} {self._result.cookie} {value_str}\r\n"  # noqa

        self.sending_buffer += f"{SERVER_DOMAIN} {ResponseCode.ENDGETCKEY.value} * {self._result.channel_name} {self._result.cookie} :End Of GETCKEY.\r\n"  # noqa


class JoinResponse(ResponseBase):
    _result: JoinResult

    def __init__(self, result: JoinResult) -> None:
        assert isinstance(result, JoinResult)
        super().__init__(result)

    def build(self) -> None:
        joiner_irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.joiner_nick_name, self._result.joiner_user_name
        )
        self.sending_buffer = f":{joiner_irc_prefix} {ResponseCode.JOIN.value} {self._result.channel_name}\r\n"


class KickResponse(ResponseBase):
    _result: KickResult

    def __init__(self, result: KickResult) -> None:
        assert isinstance(result, KickResult)
        super().__init__(result)

    def build(self) -> None:
        kicker_irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.kicker_nick_name, self._result.kicker_user_name
        )
        self.sending_buffer = f":{kicker_irc_prefix} {ResponseCode.KICK.value} {self._result.channel_name} {self._result.kickee_nick_name} :{self._result.reason}\r\n"


class ModeResponse(ResponseBase):
    _result: ModeResult

    def __init__(self, result: ModeResult) -> None:
        assert isinstance(result, ModeResult)
        super().__init__(result)

    @staticmethod
    def get_mode_str(modes):
        from .modes import encode_channel

        return encode_channel(modes)

    def build(self) -> None:
        chann_modes_str = ModeResponse.get_mode_str(self._result.channel_modes)
        if self._result.capacity:
            chann_modes_str += f" {self._result.capacity}"
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.CHANNELMODEIS.value} * {self._result.channel_name} {chann_modes_str}\r\n"


class NamesResponse(ChannelResponseBase):
    _result: NamesResult

    def __init__(self, result: NamesResult) -> None:
        assert isinstance(result, NamesResult)
        super().__init__(result)

    @staticmethod
    def get_nicks_list(data: list[NamesResultData]):
        return " ".join(
            member_prefix(user.role, user.member_modes) + user.nick_name
            for user in data
        )

    def build(self) -> None:
        nicks_str = NamesResponse.get_nicks_list(self._result.channel_nicks)
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.NAMEREPLY.value} {self._result.requester_nick_name} = {self._result.channel_name} :{nicks_str}\r\n"
        self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.ENDOFNAMES.value} {self._result.requester_nick_name} {self._result.channel_name} :End of NAMES list. \r\n"


class PartResponse(ResponseBase):
    _result: PartResult

    def __init__(self, result: PartResult) -> None:
        assert isinstance(result, PartResult)
        super().__init__(result)

    def build(self) -> None:
        leaver_irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.leaver_nick_name, self._result.leaver_user_name
        )
        self.sending_buffer = f":{leaver_irc_prefix} {ResponseCode.PART.value} {self._result.channel_name} :{self._result.reason}\r\n"


class SetChannelKeyResponse(ChannelResponseBase):
    _result: SetChannelKeyResult

    def __init__(self, result: SetChannelKeyResult) -> None:
        super().__init__(result)
        assert isinstance(result, SetChannelKeyResult)

    def build(self) -> None:
        setter_irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.setter_nick_name, self._result.setter_user_name
        )
        key_value_str = ChannelResponseBase.build_key_value_str(self._result.key_value)
        self.sending_buffer = f":{setter_irc_prefix} {ResponseCode.GETCHANKEY.value} * {self._result.channel_name} BCAST {key_value_str}\r\n"


class SetCKeyResponse(ResponseBase):
    _result: SetCKeyResult

    def __init__(self, result: SetCKeyResult) -> None:
        assert isinstance(result, SetCKeyResult)
        super().__init__(result)

    def build(self) -> None:
        kv_str = ChannelResponseBase.build_key_value_str(self._result.key_value)
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.GETCKEY.value} * {self._result.channel_name} {self._result.setter_nick_name} {self._result.cookie} {kv_str}\r\n"

        self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.ENDGETCKEY.value} * {self._result.channel_name} {self._result.setter_nick_name} {self._result.cookie} :End Of SETCKEY.\r\n"


class TopicResponse(ResponseBase):
    _result: TopicResult

    def __init__(self, result: TopicResult) -> None:
        assert isinstance(result, TopicResult)
        super().__init__(result)

    def build(self) -> None:
        if self._result.channel_topic == "" or self._result.channel_topic is None:
            self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.NOTOPIC.value} * {self._result.channel_name}\r\n"
        else:
            self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.TOPIC.value} * {self._result.channel_name} :{self._result.channel_topic}\r\n"


# region Message


class AtmResponse(ResponseBase):
    _result: AtmResult

    def __init__(self, result: AtmResult) -> None:
        assert isinstance(result, AtmResult)
        super().__init__(result)

    def build(self) -> None:
        irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.sender_nick_name, self._result.sender_user_name
        )
        self.sending_buffer = f":{irc_prefix} {ResponseCode.ATM.value} {self._result.target_name} :{self._result.message}\r\n"


class NoticeResponse(ResponseBase):
    _result: NoticeResult

    def __init__(self, result: NoticeResult) -> None:
        assert isinstance(result, NoticeResult)
        super().__init__(result)

    def build(self) -> None:
        irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.sender_nick_name, self._result.sender_user_name
        )

        target = self._result.target_name
        prefix = ":" if target.startswith("#") else ""
        self.sending_buffer = f":{irc_prefix} {ResponseCode.NOTICE.value} {target} {prefix}{self._result.message}\r\n"


class PrivateResponse(ResponseBase):
    _result: PrivateResult

    def __init__(self, result: PrivateResult) -> None:
        assert isinstance(result, PrivateResult)
        super().__init__(result)

    def build(self) -> None:
        irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.sender_nick_name, self._result.sender_user_name
        )
        self.sending_buffer = f":{irc_prefix} {ResponseCode.PRIVMSG.value} {self._result.target_name} :{self._result.message}\r\n"


class UtmResponse(ResponseBase):
    _result: UtmResult

    def __init__(self, result: UtmResult) -> None:
        assert isinstance(result, UtmResult)
        super().__init__(result)

    def build(self) -> None:
        irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.sender_nick_name, self._result.sender_user_name
        )

        self.sending_buffer = f":{irc_prefix} {ResponseCode.UTM.value} {self._result.target_name} :{self._result.message}\r\n"


class RelayResponse(ResponseBase):
    _result: RelayResult

    def __init__(self, result: RelayResult) -> None:
        assert isinstance(result, RelayResult)
        super().__init__(result)

    def build(self) -> None:
        r = self._result
        if r.allocation:
            self.sending_buffer = (
                f":{SERVER_DOMAIN} 712 {r.nick} {r.channel} {r.allocation}\r\n"
            )
        else:
            self.sending_buffer = (
                f":{SERVER_DOMAIN} 404 {r.nick} {r.channel} :Cannot send to channel\r\n"
            )


class InvitationResponse(ResponseBase):
    _result: InvitationResult

    def __init__(self, result: InvitationResult) -> None:
        assert isinstance(result, InvitationResult)
        super().__init__(result)

    def build(self) -> None:
        result = self._result
        self.sending_buffer = (
            f":{result.prefix} INVITE {result.nick} :{result.channel}\r\n"
        )


NOTICES = {
    "user_rule": "LISTUSERMODE",
    "channel_rule": "LISTCHANPROPS",
    "user_rule_saved": "SETUSERMODE",
    "channel_rule_saved": "SETCHANPROPS",
    "channel_rule_end": "LISTCHANPROPS",
    "missing_user_rule": "Failed to delete usermode",
    "missing_channel_rule": "Failed to delete chanprops",
    "authentication_failed": "Authentication failed",
    "user_saved_end": "SETUSERMODE",
    "user_rule_end": "LISTUSERMODE",
    "usermode_deleted": "Usermode deleted",
    "invalid_properties": "Invalid properties",
    "unsupported_mode": "Unsupported mode",
    "unsupported_properties": "Unsupported properties",
    "invalid_limit": "Invalid limit",
    "invalid_expiressec": "Invalid expiressec",
    "invalid_expiresinsec": "Invalid expiresinsec",
    "invalid_profileid": "Invalid profileid",
}


class ControlResponse(ResponseBase):
    _result: ControlResult

    def __init__(self, result: ControlResult) -> None:
        assert isinstance(result, ControlResult)
        super().__init__(result)

    def build(self) -> None:
        lines = []
        for reply in self._result.replies:
            target = f" {reply.recipient}" if reply.recipient else ""
            subject = reply.subject
            replies = {
                "population": (251, f":There are {reply.count} users"),
                "user": (
                    302,
                    f":{subject}=+{reply.username or 'user'}@{reply.host or 'unispy.net'}",
                ),
                "incomplete": (461, f"{subject} :Not enough parameters"),
                "unregistered": (451, ":You have not registered"),
                "registration_failed": (711, "0 \\ :Registration failed"),
                "missing_channel": (403, f"{subject} :No such channel"),
                "channel_forbidden": (482, f"{subject} :You're not channel operator"),
                "operator": (381, ":You are now an IRC operator"),
                "forbidden": (481, ":Permission Denied- You're not an IRC operator"),
                "missing_user": (401, f"{subject} :No such nick/channel"),
            }
            if reply.outcome in replies:
                command, text = replies[reply.outcome]
            else:
                command = "PRIVMSG"
                text = ":" + NOTICES[reply.outcome]
            if reply.properties is not None:
                props = reply.properties.model_copy(deep=True)
                if (
                    reply.outcome.endswith("_end")
                    or reply.outcome == "channel_rule_saved"
                ):
                    props.fields["final"] = "1"
                text += " " + encode_properties(props)
            lines.append(f":{SERVER_DOMAIN} {command}{target} {text}\r\n")
        self.sending_buffer = "".join(lines)
