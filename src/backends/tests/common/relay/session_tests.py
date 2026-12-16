from unittest import TestCase
from unittest.mock import patch

from backends.services.relay.sessions import matches, plan
from core.contracts.relay import CreateRelay
from core.settings import runtime_options


class RelayPolicyTests(TestCase):
    def test_pair_reuse_is_order_independent_and_membership_bound(self):
        endpoints = ["192.0.2.2:12", "192.0.2.1:11"]
        pair = plan(CreateRelay(kind="natneg", participants=endpoints))
        self.assertEqual(pair.max_participants, 2)
        record = dict(
            kind="natneg",
            label=None,
            max_participants=2,
            initial_participants=endpoints,
        )
        self.assertTrue(matches(pair, record))
        record["initial_participants"] = [endpoints[0]] * 2
        self.assertFalse(matches(pair, record))
        with self.assertRaises(ValueError):
            plan(CreateRelay(kind="natneg", participants=[endpoints[1]] * 2))

    def test_room_limits_and_lease_are_backend_controlled(self):
        with patch.dict(
            runtime_options,
            UNISPY_URS_MAX_PARTICIPANTS="4",
            UNISPY_URS_SESSION_TTL_SECS="30",
        ):
            room = plan(CreateRelay(kind="peerchat", ttl_secs=100))
            self.assertEqual((room.ttl_secs, room.max_participants), (30, 4))
            with self.assertRaises(ValueError):
                plan(CreateRelay(kind="peerchat", max_participants=5))
