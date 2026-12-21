from fastapi import APIRouter

import backends.protocols.gamespy.server_browser.v1.handlers as v1
import backends.protocols.gamespy.server_browser.v1.requests as v1_requests
import backends.protocols.gamespy.server_browser.v1.responses as v1_responses
import backends.protocols.gamespy.server_browser.v2.handlers as v2
import backends.protocols.gamespy.server_browser.v2.requests as v2_requests
import backends.protocols.gamespy.server_browser.v2.responses as v2_responses
from backends.library.abstractions.contracts import RESPONSES_DEF, OKResponse
from backends.urls import SERVER_BROWSER_V1, SERVER_BROWSER_V2

router = APIRouter(tags=["Server browser"])
# region V1


@router.post(f"{SERVER_BROWSER_V1}/ServerInfoHandler", responses=RESPONSES_DEF)
def server_info_v1(
    request: v1_requests.ServerListRequest,
) -> v1_responses.ServerInfoResponse:
    handler = v1.ServerInfoHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{SERVER_BROWSER_V1}/ServerListCompressHandler", responses=RESPONSES_DEF)
def server_list_v1(
    request: v1_requests.ServerListRequest,
) -> v1_responses.ServerListCompressResponse:
    handler = v1.ServerListCompressHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{SERVER_BROWSER_V1}/GroupListHandler", responses=RESPONSES_DEF)
def group_list_v1(
    request: v1_requests.ServerListRequest,
) -> v1_responses.GroupListResponse:
    handler = v1.GroupListHandler(request)
    handler.handle()
    return handler.response


# region V2


@router.post(f"{SERVER_BROWSER_V2}/ClientMessageHandler", responses=RESPONSES_DEF)
def send_message_v2(request: v2_requests.ClientMessageRequest) -> OKResponse:
    """
    Forward an opaque client payload to the registered QR listener.
    """
    handler = v2.ClientMessageHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{SERVER_BROWSER_V2}/P2PGroupRoomListHandler", responses=RESPONSES_DEF)
def p2p_group_room_list_v2(
    request: v2_requests.ServerListRequest,
) -> v2_responses.P2PGroupRoomListResponse:
    handler = v2.P2PGroupRoomListHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{SERVER_BROWSER_V2}/ServerInfoHandler", responses=RESPONSES_DEF)
def server_info_v2(
    request: v2_requests.ServerInfoRequest,
) -> v2_responses.ServerInfoResponse:
    handler = v2.ServerInfoHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{SERVER_BROWSER_V2}/ServerMainListHandler", responses=RESPONSES_DEF)
def server_list_v2(
    request: v2_requests.ServerListRequest,
) -> v2_responses.ServerMainListResponse:
    """we send all server data to client to make it have HAS_FULL_RULES_FLAG
    and will not send ServerBrowserAuxUpdateServer(sb, server, async, fullUpdate) to
    """
    handler = v2.ServerMainListHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{SERVER_BROWSER_V2}/ServerFullInfoListHandler", responses=RESPONSES_DEF)
def full_info_list_v2(
    request: v2_requests.ServerListRequest,
) -> v2_responses.ServerFullInfoListResponse:
    handler = v2.ServerFullInfoListHandler(request)
    handler.handle()
    return handler.response


if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)
    uvicorn.run(app, host="0.0.0.0", port=8080)
