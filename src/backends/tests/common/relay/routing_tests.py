from unittest import TestCase
from backends.services.relay.routing import recipients


class RoutingTests(TestCase):
    def test_broadcast_single_and_selected_delivery(self):
        members = [1, 2, 3, 4, 4, -1]
        for destinations, expected in [
            (None, [1, 3, 4]),
            ([3], [3]),
            ([1, 2, 4], [1, 4]),
            ([], []),
        ]:
            with self.subTest(destinations=destinations):
                self.assertEqual(
                    list(recipients(members, 2, int, destinations)), expected
                )
