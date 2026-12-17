"""Wire reference values and fresh-key handshake tests for SCE-RT."""

from core.settings import runtime_options
import unittest
from struct import pack
from tempfile import NamedTemporaryFile
from unittest.mock import patch

from core.contracts.gateway import Request
from frontends.sony_computer_entertainment.library.medius.session import (
    Channel,
    key_pair,
)
from frontends.sony_computer_entertainment.library.medius.wire import (
    connect,
    frame,
    parse,
    rsa_decrypt,
    rsa_encrypt,
    seal,
    unseal,
)


class WireTests(unittest.TestCase):
    def test_rust_vectors(self):
        for ps3, cipher, digest in [
            (False, "2258E3BE7DEEE4D1B83588CF", "2EF7BD66"),
            (True, "1FB4334A49C1F5E90A63AC27", "C55BAB70"),
        ]:
            key = b"B" * 64
            result = seal(key, b"Hello World!", ps3=ps3)
            self.assertEqual(result, (bytes.fromhex(cipher), bytes.fromhex(digest)))
            self.assertEqual(unseal(key, *result, ps3=ps3), b"Hello World!")
            for length in range(1, 16):
                message = bytes(range(length))
                self.assertEqual(
                    unseal(key, *seal(key, message, ps3=ps3), ps3=ps3), message
                )
            with self.assertRaises(ValueError):
                unseal(key, result[0], bytes(4), ps3=ps3)

    def test_frame_length_and_connect(self):
        for malformed in (b"", b"\x05\x01\x00", b"\x80\0\0", b"\x05\0\0X"):
            with self.assertRaises(ValueError):
                parse(malformed)
        self.assertEqual(
            connect(pack("<4xI64x17s17s", 7, b"key", b"access")),
            (1, 10, 7, "key", "access"),
        )
        with self.assertRaises(ValueError):
            connect(bytes(71))

    def test_ps3_hello_and_ready(self):
        channel = Channel(service="mas", connection_id="temporary")

        def send(packet: bytes) -> bytes:
            return channel.handshake(Request(method="TCP", body=packet)) or b""

        with (
            NamedTemporaryFile() as file,
            patch.dict(runtime_options, UNISPY_MAS_PS3_HELLO_FILE=file.name),
        ):
            file.write(bytes(500))
            file.flush()
            tag, hello, _ = parse(send(frame(0x24, pack("<2xH", 112))))
        self.assertEqual(tag, 0x25)
        n = int.from_bytes(hello[0x194 : 0x194 + 64], "big")
        client, d = key_pair()
        tag, payload, digest = parse(
            send(frame(0x12, *rsa_encrypt(n, client.to_bytes(64, "little"), True)))
        )
        self.assertEqual(tag, 0x13)
        peer = rsa_decrypt(client, d, payload, digest, True)
        for tag, body, expected in [
            (0, pack("<4xI64x", 11354), 0x22),
            (0x23, b"\x01", 7),
            (0x21, b"", 0x1A),
        ]:
            response = send(frame(tag, *seal(peer, body, 3, True)))
            self.assertEqual(response[0], 0x80 | expected)
        self.assertTrue(channel.established)
        self.assertEqual(channel.app_id, 11354)
        self.assertEqual(channel.decode(channel.encode(10, b"sample")), (10, b"sample"))
