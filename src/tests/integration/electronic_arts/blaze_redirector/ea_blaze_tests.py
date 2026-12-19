"""Blaze Redirector Fire framing and TDF reply vectors."""

from core.settings import runtime_options
import unittest
from unittest.mock import patch

from sqlalchemy.orm import Session

from backends.protocols.electronic_arts.blaze_redirector.handlers import (
    BlazeRedirectorHandler,
)
from backends.protocols.electronic_arts.blaze_redirector.requests import (
    BlazeRedirectorRequest,
)
from core.contracts.electronic_arts.blaze_redirector import FireFrame, frame_size
from core.contracts.gateway import Request
from tests.integration.support.protocol_helpers import in_session

run_blaze = in_session(BlazeRedirectorHandler, BlazeRedirectorRequest)


_PREFIX = "UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_"
_HELLO = b'\x00\x00\x00\x05\x00\x01\x00\x00\x00\x00\x00\x01'


class BlazeTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session())
        self.enterContext(
            patch.dict(
                runtime_options,
                {
                    _PREFIX + "HOST": "127.0.0.1",
                    _PREFIX + "PORT": "42127",
                    _PREFIX + "SECURE": "1",
                    "UNISPY_BLAZE_REDIRECTOR_MAX_FRAME_BYTES": "1048576",
                },
            )
        )

    def request(self, body):
        return run_blaze(self.db, Request(method="TCP", body=body))

    def test_reference_reply(self):
        packet = b'\x00%\x00\x05\x00\x01\x00\x00\x10\x00\x00\x01\x86I2\x06\x00\xda\x1b5\x03\xa2\xfc\xf4\x01\n127.0.0.1\x00\xc2\xfc\xb4\x00\x8f\x92\x05\x00\xceX\xf5\x00\x01'
        self.assertEqual(self.request(_HELLO).body, packet)
        runtime_options[_PREFIX + "SECURE"] = "off"
        self.assertEqual(self.request(_HELLO).body, packet[:-1] + b"\0")

    def test_fragmented_coalesced_and_jumbo(self):
        for context in (None, 0, 7, 0x11223344_55667788):
            for length in (0, 3, 65535, 65536):
                frame = FireFrame(
                    sequence=0xABCDE,
                    user=15,
                    component=5,
                    command=1,
                    error=12,
                    payload=bytes(length),
                    context=context,
                )
                stream = frame.build() + _HELLO
                for cut in range(14 if length >= 65536 else 12):
                    self.assertIsNone(frame_size(stream[:cut]))
                length_full = len(stream) - len(_HELLO)
                self.assertEqual(frame_size(stream), length_full)
                packet = stream[:length_full]
                self.assertEqual(FireFrame.parse(packet), frame)
                self.assertEqual(frame_size(stream[length_full:]), 12)
                reply = FireFrame.parse(self.request(packet).body)
                self.assertEqual(
                    (
                        reply.error,
                        reply.message_type,
                        reply.user,
                        reply.sequence,
                        reply.context,
                    ),
                    (0, 1, 15, frame.sequence, context),
                )
                if context and context > 2**32 - 1:
                    self.assertEqual(
                        reply.build()[12:20], b'Ufw\x88\x11"3D'
                    )

    def test_ignores_other_components_or_commands(self):
        for component, cmd, kind in [(1, 1, 0), (5, 2, 0), (5, 1, 1)]:
            data = FireFrame(
                sequence=1, message_type=kind, component=component, command=cmd
            ).build()
            response = self.request(data)
            self.assertFalse(response.close)
            self.assertEqual(response.body, b"")
        for method in ("OPEN", "CLOSE"):
            self.assertFalse(run_blaze(self.db, Request(method=method)).body)

    def test_malformed_and_over_limit(self):
        for malformed in (_HELLO[:-1], _HELLO + b"\0", b"\0\1" + _HELLO[2:]):
            self.assertTrue(self.request(malformed).close)
        runtime_options["UNISPY_BLAZE_REDIRECTOR_MAX_FRAME_BYTES"] = "8"
        with self.assertRaises(ValueError):
            frame_size(b"\0\x09" + _HELLO[2:])

    def test_configuration_failure(self):
        for key, value in (
            ("HOST", "bad host"),
            ("PORT", "0"),
            ("SECURE", "invalid"),
        ):
            with patch.dict(runtime_options, {_PREFIX + key: value}):
                self.assertEqual(self.request(_HELLO).status, 503)
        del runtime_options[_PREFIX + "PORT"]
        self.assertTrue(self.request(_HELLO).close)
