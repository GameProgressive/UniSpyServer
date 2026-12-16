import unittest

from frontends.gamespy.protocols.gcdkey.contracts.requests import (
    PacketRequest as Parser,
)
from frontends.gamespy.protocols.gcdkey.contracts.requests import xcode

from .gcdkey_fixtures import frame

# Fixed vectors for the synthetic SDK test key, never production data.


class WireTests(unittest.TestCase):
    def test_invalid_packets(self):
        for packet in (
            b"",
            xcode(b"\\ka"),
            xcode(b"\\unknown\\"),
            xcode(b"\\uoff\\\\skey\\3\0"),
            frame(-1),
            frame(skey=-2147483649),
            frame(skey=" 0"),
            frame(skey=1 << 32),
            xcode(b"\\auth\\\\pid\\42\\"),
            frame() + b"X" * 2048,
        ):
            with self.assertRaises(ValueError):
                Parser.gs_parse(packet)
