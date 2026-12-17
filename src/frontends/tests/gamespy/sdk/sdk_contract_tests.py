"""Replay UniSpySDK packets without starting the SDK or opening sockets."""

import unittest
from unittest.mock import Mock

from frontends.gamespy.protocols.nat_negotiation.applications.client import (
    Client as NatClient,
)
from frontends.gamespy.protocols.nat_negotiation.applications.handlers import (
    InitHandler,
)
from frontends.gamespy.protocols.nat_negotiation.contracts.requests import InitRequest
from frontends.gamespy.protocols.query_report.applications.client import (
    Client as QRClient,
)
from frontends.gamespy.protocols.query_report.v2.applications.handlers import (
    AvailableHandler,
)
from frontends.gamespy.protocols.query_report.v2.contracts.requests import (
    AvaliableRequest,
)


def build(handler):
    # Exercise production response construction without backend uploads.
    handler._response_construct()
    handler._response.build()
    return handler._response.sending_buffer


def availability(raw):
    return build(
        AvailableHandler(object.__new__(QRClient), AvaliableRequest.gs_parse(raw))
    )


def init(raw, addr):
    client = object.__new__(NatClient)
    client.connection = Mock(remote_ip=addr[0], remote_port=addr[1])
    return build(InitHandler(client, InitRequest.gs_parse(raw)))


class SDKContractTests(unittest.TestCase):
    def test_availability(self):
        for raw, expected in [
            ("090000000073745f6869676873636f726500", "fefd0900000000"),
            ("0900000000676d7465737400", "fefd0900000000"),
        ]:
            with self.subTest(packet=raw):
                self.assertEqual(
                    availability(bytes.fromhex(raw)), bytes.fromhex(expected)
                )

    def test_init_ack(self):
        # simpletest cookie 666, both indices, with and without USE_OWN_SOCK.
        # Replace the capture host's private address with TEST-NET-1.
        for port, raw, expected in [
            (
                52405,
                "fdfc1e666ab204000000029a010000c00002010000676d7465737400",
                "fdfc1e666ab204010000029a0100007f000001ccb5",
            ),
            (
                52405,
                "fdfc1e666ab204000000029a020000c0000201ccb5676d7465737400",
                "fdfc1e666ab204010000029a0200007f000001ccb5",
            ),
            (
                52405,
                "fdfc1e666ab204000000029a030000c0000201ccb5676d7465737400",
                "fdfc1e666ab204010000029a0300007f000001ccb5",
            ),
            (
                35252,
                "fdfc1e666ab204000000029a000001c00002010000676d7465737400",
                "fdfc1e666ab204010000029a0000017f00000189b4",
            ),
            (
                48346,
                "fdfc1e666ab204000000029a010001c00002010000676d7465737400",
                "fdfc1e666ab204010000029a0100017f000001bcda",
            ),
            (
                48346,
                "fdfc1e666ab204000000029a020001c000020189b4676d7465737400",
                "fdfc1e666ab204010000029a0200017f000001bcda",
            ),
            (
                48346,
                "fdfc1e666ab204000000029a030001c000020189b4676d7465737400",
                "fdfc1e666ab204010000029a0300017f000001bcda",
            ),
            (
                38267,
                "fdfc1e666ab204000000029a010100c00002010000676d7465737400",
                "fdfc1e666ab204010000029a0101007f000001957b",
            ),
            (
                38267,
                "fdfc1e666ab204000000029a020100c0000201957b676d7465737400",
                "fdfc1e666ab204010000029a0201007f000001957b",
            ),
            (
                38267,
                "fdfc1e666ab204000000029a030100c0000201957b676d7465737400",
                "fdfc1e666ab204010000029a0301007f000001957b",
            ),
            (
                47852,
                "fdfc1e666ab204000000029a000101c00002010000676d7465737400",
                "fdfc1e666ab204010000029a0001017f000001baec",
            ),
            (
                38419,
                "fdfc1e666ab204000000029a010101c00002010000676d7465737400",
                "fdfc1e666ab204010000029a0101017f0000019613",
            ),
            (
                38419,
                "fdfc1e666ab204000000029a020101c0000201baec676d7465737400",
                "fdfc1e666ab204010000029a0201017f0000019613",
            ),
            (
                38419,
                "fdfc1e666ab204000000029a030101c0000201baec676d7465737400",
                "fdfc1e666ab204010000029a0301017f0000019613",
            ),
        ]:
            with self.subTest(packet=raw):
                packet = bytes.fromhex(raw)
                request = InitRequest.gs_parse(packet)
                self.assertEqual(request.game_name, "gmtest")
                self.assertEqual(request.private_ip, "192.0.2.1")
                self.assertEqual(
                    request.private_port, int.from_bytes(packet[19:21], "big")
                )
                self.assertEqual(
                    init(packet, ("127.0.0.1", port)), bytes.fromhex(expected)
                )


if __name__ == "__main__":
    unittest.main()
