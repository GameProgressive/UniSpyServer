from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.library.abstractions.handler import CmdHandlerBase
from frontends.gamespy.library.abstractions.switcher import SwitcherBase

from ..aggregates.enums import CommandName
from ..contracts.requests import (
    AtmRequest,
    CdkeyRequest,
    ControlRequest,
    CryptRequest,
    GetChannelKeyRequest,
    GetCKeyRequest,
    GetKeyRequest,
    GetUdpRelayRequest,
    InviteRequest,
    JoinRequest,
    KickRequest,
    ListRequest,
    LoginPreAuthRequest,
    LoginRequest,
    ModeRequest,
    NamesRequest,
    NickRequest,
    NoticeRequest,
    PartRequest,
    PingRequest,
    PrivateRequest,
    QuitRequest,
    SetChannelKeyRequest,
    SetCKeyRequest,
    SetKeyRequest,
    TopicRequest,
    UserIPRequest,
    UserRequest,
    UtmRequest,
    WhoIsRequest,
    WhoRequest,
)
from .client import Client
from .control import ControlHandler
from .handlers import (
    ATMHandler,
    CdKeyHandler,
    CryptHandler,
    GetChannelKeyHandler,
    GetCKeyHandler,
    GetKeyHandler,
    GetUdpRelayHandler,
    InviteHandler,
    JoinHandler,
    KickHandler,
    ListHandler,
    LoginHandler,
    LoginPreAuthHandler,
    ModeHandler,
    NamesHandler,
    NickHandler,
    NoticeHandler,
    PartHandler,
    PingHandler,
    PrivateHandler,
    QuitHandler,
    SetChannelKeyHandler,
    SetCKeyHandler,
    SetKeyHandler,
    TopicHandler,
    UserHandler,
    UserIPHandler,
    UTMHandler,
    WhoHandler,
    WhoIsHandler,
)


class Switcher(SwitcherBase):
    _raw_request: str
    _client: Client

    def __init__(self, client: ClientBase, raw_request: str) -> None:
        assert isinstance(raw_request, str)
        super().__init__(client, raw_request)

    def _process_raw_request(self) -> None:
        splited_raw_requests = [
            req for req in self._raw_request.replace("\r", "").split("\n") if req
        ]
        for raw_request in splited_raw_requests:
            name = raw_request.strip(" ").split(" ")[0]
            if name not in CommandName:
                self._client.log_debug(f"Request: {name} is not a valid request.")
                continue
            self._requests.append((CommandName(name), raw_request))

    def _create_cmd_handlers(
        self, name: object, raw_request: object
    ) -> CmdHandlerBase | None:
        if not isinstance(name, CommandName) or not isinstance(raw_request, str):
            return None
        match name:
            case CommandName.PONG:
                return None
            case (
                CommandName.REGISTERNICK
                | CommandName.SETGROUP
                | CommandName.USERHOST
                | CommandName.LUSERS
                | CommandName.OPER
                | CommandName.KILL
                | CommandName.SETCHANPROPS
                | CommandName.DELCHANPROPS
                | CommandName.LISTCHANPROPS
                | CommandName.SETUSERMODE
                | CommandName.DELUSERMODE
                | CommandName.LISTUSERMODES
            ):
                return ControlHandler(
                    self._client, ControlRequest.gs_parse(raw_request)
                )
            # region General
            case CommandName.CRYPT:
                return CryptHandler(self._client, CryptRequest.gs_parse(raw_request))
            case CommandName.CDKEY:
                return CdKeyHandler(self._client, CdkeyRequest.gs_parse(raw_request))
            case CommandName.GETKEY:
                return GetKeyHandler(self._client, GetKeyRequest.gs_parse(raw_request))
            case CommandName.LIST | CommandName.LISTLIMIT:
                return ListHandler(self._client, ListRequest.gs_parse(raw_request))
            case CommandName.LOGINPREAUTH:
                return LoginPreAuthHandler(
                    self._client, LoginPreAuthRequest.gs_parse(raw_request)
                )
            case CommandName.INVITE:
                return InviteHandler(self._client, InviteRequest.gs_parse(raw_request))
            case CommandName.GETUDPRELAY:
                return GetUdpRelayHandler(
                    self._client, GetUdpRelayRequest.gs_parse(raw_request)
                )
            case CommandName.LOGIN:
                return LoginHandler(self._client, LoginRequest.gs_parse(raw_request))
            case CommandName.NICK:
                return NickHandler(self._client, NickRequest.gs_parse(raw_request))
            case CommandName.PING:
                return PingHandler(self._client, PingRequest.gs_parse(raw_request))
            case CommandName.QUIT:
                handler = QuitHandler(self._client, QuitRequest.gs_parse(raw_request))
                self._client.quit_received = True
                return handler
            case CommandName.SETKEY:
                return SetKeyHandler(self._client, SetKeyRequest.gs_parse(raw_request))
            case CommandName.USER:
                # chatConnectLogin sends an empty USER field without a fill-in callback.
                profile_id = self._client.info.login_profile_id
                if profile_id is not None and raw_request.startswith("USER  "):
                    raw_request = f"USER profile{profile_id} {raw_request[6:]}"
                return UserHandler(self._client, UserRequest.gs_parse(raw_request))
            case CommandName.USRIP:
                return UserIPHandler(self._client, UserIPRequest.gs_parse(raw_request))
            case CommandName.WHO:
                return WhoHandler(self._client, WhoRequest.gs_parse(raw_request))
            case CommandName.WHOIS:
                return WhoIsHandler(self._client, WhoIsRequest.gs_parse(raw_request))

            # Channel commands
            case CommandName.GETCHANKEY:
                return GetChannelKeyHandler(
                    self._client, GetChannelKeyRequest.gs_parse(raw_request)
                )
            case CommandName.GETCKEY:
                return GetCKeyHandler(
                    self._client, GetCKeyRequest.gs_parse(raw_request)
                )
            case CommandName.JOIN:
                return JoinHandler(self._client, JoinRequest.gs_parse(raw_request))
            case CommandName.KICK:
                return KickHandler(self._client, KickRequest.gs_parse(raw_request))
            case CommandName.MODE:
                return ModeHandler(self._client, ModeRequest.gs_parse(raw_request))
            case CommandName.NAMES:
                return NamesHandler(self._client, NamesRequest.gs_parse(raw_request))
            case CommandName.PART:
                return PartHandler(self._client, PartRequest.gs_parse(raw_request))
            case CommandName.SETCHANKEY:
                return SetChannelKeyHandler(
                    self._client, SetChannelKeyRequest.gs_parse(raw_request)
                )
            case CommandName.SETCKEY:
                return SetCKeyHandler(
                    self._client, SetCKeyRequest.gs_parse(raw_request)
                )
            case CommandName.TOPIC:
                return TopicHandler(self._client, TopicRequest.gs_parse(raw_request))

            # Message commands
            case CommandName.ATM:
                return ATMHandler(self._client, AtmRequest.gs_parse(raw_request))
            case CommandName.NOTICE:
                return NoticeHandler(self._client, NoticeRequest.gs_parse(raw_request))
            case CommandName.PRIVMSG:
                return PrivateHandler(
                    self._client, PrivateRequest.gs_parse(raw_request)
                )
            case CommandName.UTM:
                return UTMHandler(self._client, UtmRequest.gs_parse(raw_request))
            case _:
                return None
            # endregion
