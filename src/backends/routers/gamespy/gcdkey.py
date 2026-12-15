from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter
from sqlalchemy.orm import Session

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.database.engine import get_engine
from backends.protocols.gamespy.gcdkey.data import expire
from backends.protocols.gamespy.gcdkey.handlers import PacketHandler, PacketResponse
from backends.protocols.gamespy.gcdkey.requests import PacketRequest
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
    with Session(get_engine()) as session, session.begin():
        return expire(session, server_id, datetime.now(UTC))
