"""Forward committed clan updates to connected GPCM frontends via Redis."""

import hmac
import logging

import anyio
from fastapi import WebSocket, WebSocketDisconnect
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from backends.protocols.gamespy.presence_connection_manager import tickets
from core.configs import CONFIG
from core.contracts.presence_connection_manager.clan import (
    ClanNotice,
    authorization,
    enabled,
)

from .statistics import namespace

_CHANNEL = "unispy:bfmc:clans"
logger = logging.getLogger(__name__)


def notify(db: Session, actor: int, targets: list[int], message: str) -> None:
    if not targets or not enabled():
        return
    ns = namespace()
    blocked = set(
        db.scalars(
            text("""SELECT CASE WHEN profile_id=:actor THEN target_id ELSE profile_id END
                  FROM gamespy.black_list WHERE namespace_id=:ns AND (profile_id=:actor OR target_id=:actor)"""),
            {"actor": actor, "ns": ns},
        )
    )
    recipients = [pid for pid in targets if pid not in blocked]
    if not recipients:
        return
    data = ClanNotice(
        sender=actor, namespace=ns, recipients=recipients, message=message
    ).signed()
    tx = db.get_transaction()

    @event.listens_for(db, "after_commit")
    def send(session: Session) -> None:
        # Ignore SAVEPOINTs and never publish a later transaction's events.
        if session.in_nested_transaction() or session.get_transaction() is not tx:
            return
        try:
            tickets.store.publish(_CHANNEL, data)
        except RedisError:
            logger.warning("BFMC notification broker unavailable")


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

    async with (
        Redis.from_url(CONFIG.redis.url, decode_responses=True) as client,
        client.pubsub() as stream,
    ):
        await stream.subscribe(_CHANNEL)
        await stream.get_message(timeout=2)
        await ws.accept()

        async with anyio.create_task_group() as tasks:

            async def forward() -> None:
                try:
                    async for entry in stream.listen():
                        if entry["type"] != "message":
                            continue
                        try:
                            ClanNotice.verified(entry["data"])
                        except ValueError:
                            continue
                        await ws.send_text(entry["data"])
                except (WebSocketDisconnect, RedisError, OSError):
                    logger.warning("BFMC listener disconnected")
                finally:
                    tasks.cancel_scope.cancel()

            tasks.start_soon(forward)
            # Subscribers only receive. End the task on disconnect or unsolicited data.
            await ws.receive()
            tasks.cancel_scope.cancel()
