from uuid import UUID

from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.protocols.gamespy.gcdkey.handlers import ExpireHandler, PacketHandler
from backends.protocols.gamespy.gcdkey.requests import ExpireRequest, PacketRequest
from backends.protocols.gamespy.gcdkey.responses import PacketResponse
from backends.urls import GCDKEY
from core.contracts.gcdkey.results import Reply

router = APIRouter(tags=["GCDKey"])


@router.post(f"{GCDKEY}/PacketHandler", responses=RESPONSES_DEF)
def packet(request: PacketRequest) -> PacketResponse:
    handler = PacketHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{GCDKEY}/ExpireHandler", responses=RESPONSES_DEF)
def expire_sessions(server_id: UUID) -> list[Reply]:
    handler = ExpireHandler(ExpireRequest(server_id=server_id))
    handler.handle()
    return handler.response.result.replies
