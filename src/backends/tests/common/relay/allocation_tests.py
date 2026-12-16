from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

import core.contracts.base as core
from backends.services.relay import allocation
from core.settings import runtime_options


class AllocationTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(runtime_options, UNISPY_URS_API_URL=""))
        self.info = core.ClientInfo(
            server_id=uuid4(), client_ip="127.0.0.1", client_port=1000
        )
        self.a = allocation.ObservedPeer(self.info.server_id, ("127.0.0.1", 1000))
        self.b = allocation.ObservedPeer(uuid4(), ("127.0.0.1", 2000))
        self.db = Mock()

    def test_local_route_requires_two_distinct_endpoints_on_one_listener(self):
        for peers in ([self.a], [self.a, self.a], [self.a, self.b]):
            self.assertIsNone(allocation.allocate_pair(self.info, 42, peers, self.db))
        other = allocation.ObservedPeer(self.info.server_id, self.b.endpoint)
        route = allocation.allocate_pair(self.info, 42, [self.a, other], self.db)
        assert route
        self.assertEqual(route.local_peers, (self.a.endpoint, self.b.endpoint))

    def test_remote_allocation_preserves_cookie_and_never_falls_back(self):
        runtime_options["UNISPY_URS_API_URL"] = "https://relay.invalid"
        with patch.object(
            allocation, "allocate", return_value=(1, "192.0.2.10", 31001)
        ) as reserve:
            route = allocation.allocate_pair(self.info, -1, [self.a, self.b], self.db)
            self.assertEqual(route, allocation.PairRoute("192.0.2.10", 31001))
            request = reserve.call_args.args[1]
            self.assertEqual(request.label, "natneg:ffffffff")
            self.assertEqual(request.max_participants, 2)
            reserve.return_value = None
            other = allocation.ObservedPeer(self.info.server_id, self.b.endpoint)
            self.assertIsNone(
                allocation.allocate_pair(self.info, 42, [self.a, other], self.db)
            )
            self.assertIsNone(
                allocation.resolve_channel_relay(self.info, "#test", self.db)
            )
            self.db.query.assert_not_called()

    def test_channel_members_share_the_existing_udp_relay(self):
        relay = self.db.query.return_value.order_by.return_value.first.return_value
        relay.public_ip, relay.public_port = "192.0.2.11", 31002
        existing = "42 192.0.2.10 31001"
        self.db.scalar.side_effect = [None, existing]
        self.assertEqual(
            allocation.resolve_channel_relay(self.info, "#test", self.db), existing
        )
        self.assertEqual(self.db.scalar.call_args.args[1], {"channel": "#test"})

    def test_no_relay_server_skips_reservation(self):
        self.db.query.return_value.order_by.return_value.first.return_value = None
        self.assertIsNone(allocation.resolve_channel_relay(self.info, "#test", self.db))
        self.db.scalar.assert_not_called()
