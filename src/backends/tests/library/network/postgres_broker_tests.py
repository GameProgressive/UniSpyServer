import unittest
from queue import Empty, Queue
from uuid import uuid4

from backends.library.database.engine import get_engine
from backends.library.networks.postgres_broker import PostgresBroker
from core.configs import CONFIG
from core.log_manager import GLOBAL_LOGGER
from core.settings import runtime_options


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "Isolated PostgreSQL required"
)
class PostgresBrokerTests(unittest.TestCase):
    def test_fanout_and_transactions(self):
        topic = "test:" + uuid4().hex
        queues: list[Queue[str]] = [Queue(), Queue()]
        brokers = [
            PostgresBroker(topic, CONFIG.backend.postgresql.url, GLOBAL_LOGGER, q.put)
            for q in queues
        ]
        for broker in brokers:
            broker.subscribe()
            self.addCleanup(broker.unsubscribe)
        with get_engine().connect() as db:
            PostgresBroker.publish_in(db, topic, "rollback")
            db.rollback()
        message = "跨进程" * 3000
        with get_engine().begin() as db:
            for _ in range(2):
                PostgresBroker.publish_in(db, topic, message)
            with self.assertRaises(Empty):
                queues[0].get(timeout=0.1)
        brokers[0].publish_message("done")
        for q in queues:
            self.assertEqual(
                [q.get(timeout=3) for _ in range(3)], [message, message, "done"]
            )
