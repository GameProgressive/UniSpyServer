from unittest import TestCase
from backends.services.relay.routing import recipients


class RoutingTests(TestCase):
    def test_broadcast_single_and_masked_delivery(self):
        members = [1, 2, 3, 4, 4, -1]
        for mask, expected in [
            (-1, [1, 3, 4]),
            (1 << 3, [3]),
            (0b10110, [1, 4]),
            (0, []),
        ]:
            with self.subTest(mask=mask):
                self.assertEqual(list(recipients(members, 2, int, mask)), expected)
