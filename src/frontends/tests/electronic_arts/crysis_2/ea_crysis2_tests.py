import hashlib
import unittest

from frontends.electronic_arts.protocols.crysis_2.contracts import crysis_codec as codec


class CodecTests(unittest.TestCase):
    def test_unkeyed_wire_vector(self):
        expected = bytes.fromhex(
            "26fea192d674b254dc37e00bf06bd146282d6eefbd7a9448d2a7ef6f99794f07ab544f30"
        )
        xml = b"<PlaylistRSS/>\n"
        self.assertEqual(codec.protect(xml, level=0), expected)
        self.assertEqual(codec.unprotect(expected, b"", b"", len(xml)), xml)

    def test_keyed_wire_vector(self):
        expected = bytes.fromhex(
            "9b18adc638903f28c001e60526503ecc21dfac16cd09ba4981cb5b3aa45e8c7a59"
        )
        key, salt = bytes(range(37)), b"x" * 37
        self.assertEqual(codec.protect(b"<datapatch/>", key, salt, level=0), expected)
        self.assertEqual(codec.unprotect(expected, key, salt, 1024), b"<datapatch/>")

    def test_encoding_failures(self):
        packed = codec.protect(bytes(10000))
        with self.assertRaises(ValueError):
            codec.unprotect(packed, b"", b"", 1024)
        for item in (packed[:-1], packed[:16], packed + b"x"):
            with self.assertRaises(ValueError):
                codec.unprotect(item, b"", b"", 1 << 20)
        raw = codec._stream(packed, b"")[:-16]
        for data in (raw[:-1], raw + b"x", b"\xff"):
            # Even a correctly signed envelope has to contain one exact stream.
            packet = codec._stream(data + hashlib.md5(data).digest(), b"")
            with self.assertRaises(ValueError):
                codec.unprotect(packet, b"", b"", 1 << 20)
