from frontends.gamespy.library.encryption.gs_encryption import CLIENT_KEY, SERVER_KEY
from frontends.gamespy.protocols.chat.abstractions.contracts import (
    SERVER_DOMAIN,
    ResponseBase,
)
from frontends.gamespy.protocols.chat.abstractions.handler import ChannelResponseBase
from frontends.gamespy.protocols.chat.aggregates.enums import (
    ResponseCode,
    WhoRequestType,
)
from frontends.gamespy.protocols.chat.contracts.results import (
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
    def __init__(self) -> None:
        pass

    def build(self) -> None:
        self.sending_buffer = (
            f":{SERVER_DOMAIN} {ResponseCode.CDKEY.value} * 1 :Authenticated.\r\n"  # noqa
        )


class CryptResponse(ResponseBase):
    def __init__(self) -> None:
        pass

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
        self._result = result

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
        self._result = result

    def build(self) -> None:
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.LOGIN.value} * {self._result.user_id} {self._result.profile_id}\r\n"  # noqa


class NickResponse(ResponseBase):
    _result: NickResult

    def __init__(self, result: NickResult) -> None:
        assert isinstance(result, NickResult)
        self._result = result

    def build(self) -> None:
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.WELCOME.value} {self._result.nick_name} :Welcome to UniSpy!\r\n"  # noqa


class PingResponse(ResponseBase):
    _result: PingResult

    def __init__(self, result: PingResult) -> None:
        assert isinstance(result, PingResult)
        self._result = result

    def build(self) -> None:
        requester_irc_prefix = ResponseBase.build_irc_user_prefix(
            self._result.nick_name, self._result.user_name
        )
        self.sending_buffer = f":{requester_irc_prefix} {ResponseCode.PONG.value}\r\n"


class UserIPResponse(ResponseBase):
    _result: UserIPResult

    def __init__(self, result: UserIPResult) -> None:
        assert isinstance(result, UserIPResult)
        self._result = result

    def build(self) -> None:
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.USRIP.value} :@{self._result.remote_ip}\r\n"


class WhoIsResponse(ResponseBase):
    _result: WhoIsResult

    def __init__(self, result: WhoIsResult) -> None:
        assert isinstance(result, WhoIsResult)
        self._result = result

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

    def build(self):
        self.sending_buffer = ""
        for info in self._result.infos:
            self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.WHOREPLY.value} * {info.channel_name} {info.user_name} {info.public_ip_addr} * {info.nick_name} {info.modes} *\r\n"  # noqa

        if self._result.request_type == WhoRequestType.GET_CHANNEL_USER_INFO:
            # if len(self._result.infos) > 0:
            self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.ENDOFWHO.value} * {self._result.channel_name} * :End of WHO.\r\n"  # noqa
        elif self._result.request_type == WhoRequestType.GET_USER_INFO:
            # if len(self._result.infos) > 0:
            self.sending_buffer += f":{SERVER_DOMAIN} {ResponseCode.ENDOFWHO.value} * {self._result.nick_name} * :End of WHO.\r\n"  # noqa


# region Channel


class GetChannelKeyResponse(ChannelResponseBase):
    _result: GetChannelKeyResult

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
    def get_mode_str(modes: list[str]):
        if len(modes) == 0:
            return ""
        modes_str = "+"
        for m in modes:
            modes_str += m
        return modes_str

    def build(self) -> None:
        chann_modes_str = ModeResponse.get_mode_str(self._result.channel_modes)
        self.sending_buffer = f":{SERVER_DOMAIN} {ResponseCode.CHANNELMODEIS.value} * {self._result.channel_name} {chann_modes_str}\r\n"


class NamesResponse(ChannelResponseBase):
    _result: NamesResult

    def __init__(self, result: NamesResult) -> None:
        assert isinstance(result, NamesResult)
        super().__init__(result)

    @staticmethod
    def get_nicks_list(data: list[NamesResultData]):
        nicks_str = ""
        for i in range(len(data)):
            user = data[i]
            assert isinstance(user.is_channel_creator, bool)
            assert isinstance(user.nick_name, str)
            if user.is_channel_creator:
                nicks_str += f"@{user.nick_name}"
            else:
                nicks_str += user.nick_name
            # use space as seperator
            if i != (len(data) - 1):
                nicks_str += " "
        return nicks_str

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

        self.sending_buffer = f":{irc_prefix} {ResponseCode.NOTICE.value} {self._result.target_name} {self._result.message}\r\n"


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


from core.contracts.chat.results import RelayResult


class RelayResponse(ResponseBase):
    _result: RelayResult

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
    def __init__(self, prefix: str, nick: str, channel: str):
        self.sending_buffer = f":{prefix} INVITE {nick} :{channel}\r\n"

    def build(self) -> None:
        pass
