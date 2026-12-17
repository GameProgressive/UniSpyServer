import struct
import unittest

from frontends.activision.protocols.tony_hawk.contracts import wire

from .publisher_th_fixtures import _FILE, _HEADERS, _KINDS, _fields, _request


class WireTests(unittest.TestCase):
    def test_checksum_and_motds(self):
        for data, expected in (
            (b"parks", 0x5BE5569F),
            (b"skaters", 0x07364EA1),
            (b"tricks", 0x1E26FD3E),
            (b"goals", 0x38DBE1D0),
            (b"", 0),
        ):
            self.assertEqual(wire.checksum(data), expected)
        self.assertEqual(wire.checksum(b"A/B"), wire.checksum(b"a\\b"))
        self.assertEqual(
            wire.motd("thug", "Welcome to UniSpy."), b"2039516426 0 Welcome to UniSpy."
        )
        for message in ("A", "AB", "ABC", "ABCD"):
            tail = b"\x01\x02\x03"
            packet = bytes(b ^ 0x6D for b in wire.motd("thug2", message, tail=tail))
            checksum, size = struct.unpack("<II", packet[:8])
            self.assertEqual(checksum, wire.checksum(packet[8:]))
            self.assertEqual(size, len(packet) - 8)
            self.assertTrue(packet[8:].startswith(message.encode() + b"\0"))
            self.assertEqual(packet[8 + ((len(message) + 4) & ~3) :], tail)
        for args in (
            ("thug", "x" * 1024, 0, b""),
            ("thug2", "x", 0, bytes(25600)),
            ("thug", "x\n", 0, b""),
        ):
            with self.assertRaises(ValueError):
                wire.motd(*args)

    def test_lossless_console_text(self):
        for data in (bytes(range(256)), "é\ue000☃".encode(), b"Ren\xe9"):
            self.assertEqual(wire._encode(wire._decode(data)), data)
        self.assertEqual(wire._encode("a☃", 3), b"a")
        self.assertEqual(wire._encode(wire._decode(b"a\xffb"), 2), b"a\xff")

    def test_upload_parsing(self):
        for kind in _KINDS:
            fields, name, data = wire.multipart(
                _HEADERS["content-type"], _request(kind).body
            )
            self.assertEqual((fields, name, data), (_fields(kind), b"My Park", _FILE))
            item = wire.Upload.parse(fields, name, data)
            self.assertIn(
                _KINDS[kind][2], item.listing("x", published=True, size=len(_FILE))
            )
        good = _request().body
        for bad in (
            good[:-5],
            good + good,
            _request(duplicate=b"cat").body,
            b"",
            good.replace(b"name=", b"bad="),
        ):
            with self.assertRaises(ValueError):
                wire.multipart(_HEADERS["content-type"], bad)

    def test_reject_invalid_uploads(self):
        for update in (
            {"description": b"bad:field"},
            {"player": b"bad\n"},
            {"height": b"10000"},
            {"num_pieces": b"-1"},
            {"unknown": b"0"},
            {"checksum": b"1"},
            {"tod_script": b"12"},
        ):
            with self.assertRaises(ValueError):
                wire.Upload.parse({**_fields(), **update}, b"Park", _FILE)
        for name in (b"", b"../outside", b"a\\b", b".".rjust(26, b"x")):
            with self.assertRaises(ValueError):
                wire.Upload.parse(_fields(), name, _FILE)
        for body in (b"", bytes(wire.MAX_FILE + 1)):
            with self.assertRaises(ValueError):
                wire.Upload.parse(
                    {**_fields(), "checksum": str(wire.checksum(body)).encode()},
                    b"Park",
                    body,
                )
