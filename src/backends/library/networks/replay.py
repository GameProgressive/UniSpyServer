"""LISTEN wakes the owner. The PostgreSQL event log survives socket failover."""

import asyncio
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.websockets import WebSocketDisconnect
from backends.library.database.engine import get_engine
from backends.library.database.identity import Subscription, Receipt
from backends.library.database.protocols.common import CommonBrokerEvents as Event
from backends.services import deployment
from backends.services.frontend_auth import owner


class Stream:
    def __init__(self, ws, topic):
        self.owner = owner(ws.scope["frontend"])
        self.server = UUID(ws.query_params["server_id"])
        self.topic = topic
        self.id = uuid4()

    def register(self):
        with Session(get_engine()) as db, db.begin():
            values = dict(
                stream_id=self.id,
                node_id=deployment.provider.instance,
                updated_at=func.clock_timestamp(),
            )
            db.execute(
                insert(Subscription)
                .values(
                    owner_id=self.owner,
                    server_id=self.server,
                    topic=self.topic,
                    started_at=func.clock_timestamp(),
                    **values,
                )
                .on_conflict_do_update(
                    index_elements=[
                        Subscription.owner_id,
                        Subscription.server_id,
                        Subscription.topic,
                    ],
                    set_=values,
                )
            )

    def pending(self):
        with Session(get_engine()) as db, db.begin():
            route = db.get(Subscription, (self.owner, self.server, self.topic))
            if not route or route.stream_id != self.id:
                return None
            route.updated_at = func.clock_timestamp()
            seen = (
                select(Receipt.event_id)
                .where(
                    Receipt.owner_id == self.owner,
                    Receipt.server_id == self.server,
                    Receipt.event_id == Event.id,
                )
                .exists()
            )
            return (
                db.query(Event.id, Event.payload)
                .where(
                    Event.topic == self.topic,
                    Event.recorded_at >= route.started_at,
                    Event.expires_at > func.clock_timestamp(),
                    ~seen,
                )
                .order_by(Event.recorded_at, Event.id)
                .limit(128)
                .all()
            )

    def ack(self, event):
        with Session(get_engine()) as db, db.begin():
            current = db.get(
                Subscription,
                (self.owner, self.server, self.topic),
                with_for_update=True,
            )
            if current is None or current.stream_id != self.id:
                return
            if db.get(Event, event, with_for_update={"read": True}):
                db.execute(
                    insert(Receipt)
                    .values(owner_id=self.owner, server_id=self.server, event_id=event)
                    .on_conflict_do_nothing()
                )

    async def run(self, ws, wake, verify):
        incoming = asyncio.create_task(ws.receive())
        try:
            while True:
                wake.clear()
                batch = await run_in_threadpool(self.pending)
                if batch is None:
                    return await ws.close(code=1000)
                if not batch:
                    signal = asyncio.create_task(wake.wait())
                    try:
                        await asyncio.wait(
                            [signal, incoming],
                            timeout=5,
                            return_when=asyncio.FIRST_COMPLETED,
                        )
                        if incoming.done():
                            return
                    finally:
                        signal.cancel()
                    continue
                for event, payload in batch:
                    try:
                        await run_in_threadpool(verify, payload)
                    except ValueError:
                        await run_in_threadpool(self.ack, event)
                        continue
                    await ws.send_json(
                        {"event_id": str(event), "opaque_payload": payload}
                    )
                    reply = await asyncio.wait_for(incoming, 15)
                    if reply.get("text") != str(event):
                        return
                    await run_in_threadpool(self.ack, event)
                    incoming = asyncio.create_task(ws.receive())
        except (WebSocketDisconnect, OSError, TimeoutError):
            return
        finally:
            incoming.cancel()
            await asyncio.gather(incoming, return_exceptions=True)
