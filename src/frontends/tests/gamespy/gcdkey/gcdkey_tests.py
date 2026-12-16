import unittest

from frontends.gamespy.protocols.gcdkey.contracts.requests import (
    PacketRequest as Parser,
)
from frontends.gamespy.protocols.gcdkey.contracts.requests import xcode

# Fixed vectors for the synthetic SDK test key, never production data.
HASH = "018723ee49ad18040af6e7d49501ab50"
AUTH = HASH + "00112233d707085e3bd0e51c010b8c04c028f37f"


def frame(product: int = 42, skey: int | str = -1, response: str = AUTH) -> bytes:
    return xcode(
        f"\\auth\\\\pid\\{product}\\ch\\test-challenge\\resp\\{response}\\ip\\-2147483648\\skey\\{skey}\\reqproof\\1\\".encode()
    )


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
