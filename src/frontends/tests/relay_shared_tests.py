from unittest import TestCase
from unittest.mock import Mock

from frontends.library.network.relay.rate_limit import Budget
from frontends.library.network.relay.registry import Registry
from frontends.library.network.relay.routing import fanout, recipients
from frontends.library.network.relay.session import Session


class SharedTests(TestCase):
    def test_ttl_and_members(self):
        rooms = Registry()
        room = rooms[1] = Session(2, 30, 0)
        a, b = Mock(), Mock()
        room.attach(1, a)
        room.attach(2, b)
        with self.assertRaises(ValueError):
            room.attach(3, Mock())
        room.touch(2)
        self.assertEqual(rooms.due(31), [])
        self.assertEqual(rooms.due(32), [room])
        room.disconnect_all()
        room.disconnect_all()
        a.on_disconnected.assert_called_once()
        b.on_disconnected.assert_called_once()

    def test_routing(self):
        members = {1: "a", 2: "b", 3: "c"}
        self.assertEqual(recipients(members, 4), ())
        self.assertEqual(recipients(members, 1, {1, 3, 4}), ("c",))
        send = Mock(side_effect=[OSError(), None])
        fanout(recipients(members, 1), send)
        self.assertEqual(send.call_count, 2)

    def test_budget(self):
        budget = Budget(3, 10)
        self.assertTrue(budget.admit(0, 5, 2))
        self.assertFalse(budget.admit(0, 1, 1))
        self.assertTrue(budget.admit(1, 1, 3))
        self.assertFalse(budget.admit(1, 1, 1))
