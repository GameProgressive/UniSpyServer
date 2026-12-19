"""Exercise the same PostgreSQL locks used by independent backend workers."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import TestCase, skipUnless
from uuid import uuid4

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

import core.contracts.relay_requests as fnt
from backends.library.database.common import RelayLease
from backends.library.database.engine import get_engine
from backends.services.relay import leases
from core.contracts.relay import CreateRelay
from core.settings import runtime_options


def execute(owner, command):
    with Session(get_engine()) as session, session.begin():
        return leases.execute(owner, command, session)


@skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class RelayLeaseTests(TestCase):
    def setUp(self):
        self.owner = uuid4()
        self.first, self.second = uuid4().hex, uuid4().hex
        self.addCleanup(
            execute,
            self.owner,
            fnt.LeaseCommand(action="close", sessions=[self.first, self.second]),
        )
        self.open = fnt.LeaseCommand(
            action="open",
            sessions=[self.first],
            allocation=CreateRelay(kind="peerchat", max_participants=1),
        )
        self.assertEqual(execute(self.owner, self.open).capacity, 1)

    def test_owner_isolation_and_no_late_renewal(self):
        other = uuid4()
        renew = fnt.LeaseCommand(action="renew", sessions=[self.first])
        close = fnt.LeaseCommand(action="close", sessions=[self.first])
        execute(other, close)
        self.assertFalse(execute(other, renew).durations)
        self.assertIn(self.first, execute(self.owner, renew).durations)

        join = fnt.LeaseCommand(
            action="join", sessions=[self.first], participant="192.0.2.1:1100"
        )
        for _ in range(2):
            self.assertIn(self.first, execute(self.owner, join).durations)
        second = join.model_copy(update={"participant": "192.0.2.1:2200"})
        self.assertFalse(execute(self.owner, second).durations)
        execute(self.owner, close)
        self.assertFalse(execute(self.owner, renew).durations)

    def test_concurrent_join_cannot_exceed_capacity(self):
        barrier = Barrier(2, timeout=5)

        def join(port):
            command = fnt.LeaseCommand(
                action="join", sessions=[self.first], participant=f"192.0.2.1:{port}"
            )
            barrier.wait()
            return bool(execute(self.owner, command).durations)

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(join, (1100, 2200)), [True, False])

    def test_expired_session_is_not_renewed_and_is_pruned_on_open(self):
        self.assertFalse(execute(self.owner, self.open).durations)
        with get_engine().begin() as db:
            db.execute(
                update(RelayLease)
                .where(RelayLease.owner_id == self.owner)
                .values(expires_at=func.clock_timestamp())
            )
        renew = fnt.LeaseCommand(action="renew", sessions=[self.first, self.second])
        self.assertFalse(execute(self.owner, renew).durations)
        self.assertFalse(
            execute(
                self.owner,
                fnt.LeaseCommand(
                    action="join", sessions=[self.first], participant="192.0.2.1:1100"
                ),
            ).durations
        )
        execute(self.owner, self.open.model_copy(update={"sessions": [self.second]}))
        self.assertEqual(list(execute(self.owner, renew).durations), [self.second])
        with get_engine().connect() as db:
            self.assertEqual(
                db.scalars(
                    select(RelayLease.session_id).where(
                        RelayLease.owner_id == self.owner
                    )
                ).all(),
                [self.second],
            )
