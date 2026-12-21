from fastapi import APIRouter, FastAPI, Query, WebSocket

from backends.library.abstractions.contracts import RESPONSES_DEF, OKResponse, Response
from backends.protocols.gamespy.chat.brocker import (
    get_manager,
    launch_brocker,
)
from backends.protocols.gamespy.chat.control import (
    ControlHandler,
)
from backends.protocols.gamespy.chat.handlers import (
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
    MessageBroadcastHandler,
    ModeHandler,
    NamesHandler,
    NickHandler,
    NoticeHandler,
    PartHandler,
    PingHandler,
    PrivateHandler,
    QuitHandler,
    SetCKeyHandler,
    SetKeyHandler,
    TopicHandler,
    UserHandler,
    WhoHandler,
    WhoIsHandler,
)
from backends.protocols.gamespy.chat.requests import (
    AtmRequest,
    BroadcastRequest,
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
    SetGroupRequest,
    SetKeyRequest,
    TopicRequest,
    UserIPRequest,
    UserRequest,
    UtmRequest,
    WebsocketIpBindRequest,
    WhoIsRequest,
    WhoRequest,
)
from backends.protocols.gamespy.chat.responses import (
    AtmResponse,
    ControlResponse,
    CryptResponse,
    GetChannelKeyResponse,
    GetCKeyResponse,
    GetKeyResponse,
    JoinResponse,
    KickResponse,
    ListResponse,
    LoginResponse,
    ModeResponse,
    NamesResponse,
    NickResponse,
    NoticeResponse,
    PartResponse,
    PingResponse,
    PrivateResponse,
    RelayResponse,
    SetChannelKeyResponse,
    SetCKeyResponse,
    TopicResponse,
    UtmResponse,
    WhoIsResponse,
    WhoResponse,
)
from backends.urls import CHAT

router = APIRouter(lifespan=launch_brocker, tags=["Chat"])
client_pool = {}


@router.post(f"{CHAT}/MessageBroadcast", responses=RESPONSES_DEF)
def publish_message(request: BroadcastRequest) -> OKResponse:
    """
    client send broadcast message to this route, it will broadcast to PostgreSQL and websocket clients which should be receive message
    """
    MessageBroadcastHandler.broadcast_global(request.data)
    return OKResponse()


@router.websocket(f"{CHAT}/ws")
async def websocket_endpoint(ws: WebSocket, server_id: str = Query(...)):
    """
    websocket is only for sennd message to frontend client,
    it will not receive any message from frontend
    """
    if ws.scope.get("event_ack"):
        from backends.library.networks.event_listener import forward_events

        await forward_events(
            ws,
            "chat",
            lambda payload: MessageBroadcastHandler.check_destination(
                payload, server_id
            ),
        )
        return
    await get_manager().accept_websocket(ws, server_id)


@router.post(f"{CHAT}/WebsocketIpBind", responses=RESPONSES_DEF)
def client_ip_bind(request: WebsocketIpBindRequest) -> None:
    if request.data.client_ws_address in get_manager().client_pool:
        client = get_manager().client_pool[request.data.client_ws_address]
        del get_manager().client_pool[request.data.client_ws_address]
        get_manager().client_pool[request.data.client_ip_address] = client


# region General


@router.post(f"{CHAT}/CdKeyHandler", responses=RESPONSES_DEF)
def cdkey(request: CdkeyRequest) -> OKResponse:
    handler = CdKeyHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/GetKeyHandler", responses=RESPONSES_DEF)
def getkey(request: GetKeyRequest) -> GetKeyResponse:
    handler = GetKeyHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/GetUdpRelayHandler", responses=RESPONSES_DEF)
def get_udp_relay(request: GetUdpRelayRequest) -> RelayResponse:
    handler = GetUdpRelayHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/InviteHandler", responses=RESPONSES_DEF)
def invite(request: InviteRequest) -> OKResponse:
    handler = InviteHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/ControlHandler", responses=RESPONSES_DEF)
def control(request: ControlRequest) -> ControlResponse:
    handler = ControlHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/ListHandler", responses=RESPONSES_DEF)
def list_data(request: ListRequest) -> ListResponse:
    handler = ListHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/LoginPreAuthHandler", responses=RESPONSES_DEF)
def login_pre_auth(request: LoginPreAuthRequest) -> LoginResponse:
    handler = LoginPreAuthHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/LoginHandler", responses=RESPONSES_DEF)
def login(request: LoginRequest) -> LoginResponse:
    handler = LoginHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/NickHandler", responses=RESPONSES_DEF)
def nick(request: NickRequest) -> NickResponse:
    handler = NickHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/PingHandler", responses=RESPONSES_DEF)
def ping(request: PingRequest) -> PingResponse:
    handler = PingHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/QuitHandler", responses=RESPONSES_DEF)
def quit(request: QuitRequest) -> OKResponse:
    handler = QuitHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/SetKeyHandler", responses=RESPONSES_DEF)
def set_key(request: SetKeyRequest) -> OKResponse:
    handler = SetKeyHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/UserHandler", responses=RESPONSES_DEF)
def user(request: UserRequest) -> OKResponse:
    handler = UserHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/UserIPHandler", responses=RESPONSES_DEF)
def user_ip(request: UserIPRequest) -> OKResponse:
    return OKResponse()


@router.post(f"{CHAT}/WhoHandler", responses=RESPONSES_DEF)
def who(request: WhoRequest) -> WhoResponse:
    handler = WhoHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/WhoIsHandler", responses=RESPONSES_DEF)
def whois(request: WhoIsRequest) -> WhoIsResponse:
    handler = WhoIsHandler(request)
    handler.handle()
    return handler.response


# region channel
@router.post(f"{CHAT}/GetChannelKeyHandler", responses=RESPONSES_DEF)
def get_channel_key(request: GetChannelKeyRequest) -> GetChannelKeyResponse:
    handler = GetChannelKeyHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/GetCKeyHandler", responses=RESPONSES_DEF)
def get_ckey(request: GetCKeyRequest) -> GetCKeyResponse:
    handler = GetCKeyHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/JoinHandler", responses=RESPONSES_DEF)
def join(request: JoinRequest) -> JoinResponse:
    handler = JoinHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/KickHandler", responses=RESPONSES_DEF)
def kick(request: KickRequest) -> KickResponse:
    handler = KickHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/ModeHandler", responses=RESPONSES_DEF)
def mode(request: ModeRequest) -> ModeResponse | OKResponse:
    handler = ModeHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/NamesHandler", responses=RESPONSES_DEF)
def names(request: NamesRequest) -> NamesResponse:
    handler = NamesHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/PartHandler", responses=RESPONSES_DEF)
def part(request: PartRequest) -> PartResponse:
    handler = PartHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/SetChannelKeyHandler", responses=RESPONSES_DEF)
def set_channel_key(request: SetChannelKeyRequest) -> SetChannelKeyResponse:
    raise NotImplementedError()


@router.post(f"{CHAT}/SetCKeyHandler", responses=RESPONSES_DEF)
def set_c_key(request: SetCKeyRequest) -> SetCKeyResponse:
    handler = SetCKeyHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/SetGroupHandler", responses=RESPONSES_DEF)
def set_group(request: SetGroupRequest) -> Response:
    raise NotImplementedError()


@router.post(f"{CHAT}/TopicHandler", responses=RESPONSES_DEF)
def topic(request: TopicRequest) -> TopicResponse:
    handler = TopicHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/CryptHandler", responses=RESPONSES_DEF)
def crypt(request: CryptRequest) -> CryptResponse:
    handler = CryptHandler(request)
    handler.handle()
    return handler.response


# region Message


@router.post(f"{CHAT}/ATMHandler", responses=RESPONSES_DEF)
def atm(request: AtmRequest) -> AtmResponse:
    raise NotImplementedError()


@router.post(f"{CHAT}/NoticeHandler", responses=RESPONSES_DEF)
def notice(request: NoticeRequest) -> NoticeResponse:
    handler = NoticeHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/PrivateHandler", responses=RESPONSES_DEF)
def private(request: PrivateRequest) -> PrivateResponse:
    handler = PrivateHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CHAT}/UTMHandler", responses=RESPONSES_DEF)
def utm(request: UtmRequest) -> UtmResponse:
    raise NotImplementedError()


if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)
    uvicorn.run(app, host="0.0.0.0", port=8080)
