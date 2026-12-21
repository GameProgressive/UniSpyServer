import unittest

from frontends.electronic_arts.library.codec import decode, encode


class FrameTests(unittest.TestCase):
    def test_reference_bytes(self):
        wire = b"acct\x11\x22\x33\x44\0\0\0\x23TXN=Hello\nname=SpyGuy\n\0"
        self.assertEqual(
            encode("acct", 0x11223344, {"TXN": "Hello", "name": "SpyGuy"}), wire
        )
        self.assertEqual(decode(wire).get("NaMe"), "SpyGuy")
        self.assertEqual(encode("fsys", 0, {}), b"fsys\0\0\0\0\0\0\0\x0d\0")
        for bad in (
            wire[:-1],
            wire + wire,
            b"!" + wire[1:],
            wire[:8],
            wire[:-2] + b"\0\0",
        ):
            with self.assertRaises(ValueError):
                decode(bad)
        with self.assertRaises(ValueError):
            encode("acct", 0, {"bad": "\nTXN=x"})
        with self.assertRaises(ValueError):
            encode("acct", 0, {"data": "x" * 16384})
