"""Forward committed clan updates to connected GPCM frontends via PostgreSQL."""

import hmac

from fastapi import WebSocket
from sqlalchemy.orm import Session

from backends.library.networks.event_listener import forward_events
from backends.library.networks.postgres_broker import PostgresBroker
from backends.protocols.gamespy.presence_connection_manager.clan_auth import (
    ClanNotice,
    authorization,
    enabled,
)

from core.contracts.presence_connection_manager.clan import ClanEvent

from . import data as storage
from .statistics import namespace

_CHANNEL = "unispy:bfmc:clans"


def notify(
    db: Session, actor: int, targets: list[int], event: ClanEvent, message: str = ""
) -> None:
    if not targets or not enabled():
        return
    ns = namespace()
    blocked = set(storage.select_black_list(db, {"actor": actor, "ns": ns}))
    recipients = [pid for pid in targets if pid not in blocked]
    if not recipients:
        return
    data = ClanNotice(
        sender=actor, namespace=ns, recipients=recipients, event=event, message=message
    ).signed()
    PostgresBroker.publish_in(db, _CHANNEL, data)


async def listen(ws: WebSocket) -> None:
    try:
        auth = ws.headers.getlist("authorization")
        ok = (
            enabled()
            and len(auth) == 1
            and hmac.compare_digest(auth[0].encode(), authorization().encode())
        )
    except ValueError:
        ok = False
    if not ok:
        await ws.close(code=1008)
        return

    await forward_events(ws, _CHANNEL, ClanNotice.verified)
