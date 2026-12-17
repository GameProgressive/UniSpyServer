import hmac

from fastapi import WebSocket
from sqlalchemy.orm import Session

from backends.library.networks.event_listener import forward_events
from backends.library.networks.postgres_broker import PostgresBroker
from core.contracts.presence_connection_manager.notifications import (
    authorization,
    enabled,
    signed,
    verified,
)
from core.contracts.presence_connection_manager.social import BuddyEventsResult

_CHANNEL = "unispy:gp:presence"


def publish(result: BuddyEventsResult, session: Session) -> None:
    if enabled():
        for event in result.events:
            PostgresBroker.publish_in(session, _CHANNEL, signed(event))
        # Subscribers also include the originating frontend.
        result.events.clear()


async def listen(ws: WebSocket) -> None:
    auth = ws.headers.getlist("authorization")
    if (
        not enabled()
        or len(auth) != 1
        or not hmac.compare_digest(auth[0].encode(), authorization().encode())
    ):
        await ws.close(code=1008)
        return
    await forward_events(ws, _CHANNEL, verified)
