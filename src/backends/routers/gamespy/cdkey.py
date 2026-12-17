from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.protocols.gamespy.cdkey.handlers import ExpireHandler, PacketHandler
from backends.protocols.gamespy.cdkey.requests import ExpireRequest, PacketRequest
from backends.protocols.gamespy.cdkey.responses import PacketResponse
from backends.urls import CDKEY
from core.contracts.cdkey.results import Reply

router = APIRouter(tags=["CDKey"])


@router.post(f"{CDKEY}/PacketHandler", responses=RESPONSES_DEF)
def packet(request: PacketRequest) -> PacketResponse:
    handler = PacketHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{CDKEY}/ExpireHandler", responses=RESPONSES_DEF)
def expire_sessions(request: ExpireRequest) -> list[Reply]:
    handler = ExpireHandler(request)
    handler.handle()
    return handler.response.result.replies
