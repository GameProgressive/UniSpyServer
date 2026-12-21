"""Regression tests for the business envelopes produced by protocol adapters."""

import hashlib
import unittest
from copy import deepcopy
from unittest.mock import Mock

from core.contracts.nintendo_wifi_connection.http import Request, Response
from frontends.gamespy.library.title_keys import TITLE_KEYS, TITLE_NAMES
from frontends.library.passwords import derive
from frontends.nintendo_wifi_connection.protocols.nintendo_authentication_server.applications.handlers import (
    NASHandler,
)
from frontends.nintendo_wifi_connection.protocols.wapp.contracts.wire import exchange


class BoundaryTests(unittest.TestCase):
    def test_salt_then_candidate(self):
        captured = []
        salt = bytes(range(16))

        def send(path, fields):
            captured.append(deepcopy(fields))
            return {"password_salt": salt.hex()} if fields.get("salt_lookup") else {}

        handler = NASHandler(Mock(), send)
        handler.dispatch(
            "/nas",
            {
                "method": "POST",
                "path": "/ac",
                "fields": {"action": "login", "userid": "42", "passwd": "test-only"},
            },
        )
        self.assertEqual(len(captured), 2)
        self.assertNotIn("passwd", captured[0]["fields"])
        self.assertNotIn("test-only", repr(captured))
        expected = hashlib.pbkdf2_hmac("sha256", b"test-only", salt, 600000)
        self.assertEqual(captured[1]["fields"]["passwd"], (salt + expected).hex())
        self.assertFalse(captured[1].get("salt_lookup"))

    def test_bad_salt(self):
        with self.assertRaises(ValueError):
            derive(b"x", "00")

    def test_title_lookup(self):
        self.assertEqual(TITLE_KEYS[TITLE_NAMES[1]], "HA6zkS")

    def test_cache_headers_stay_local(self):
        def post(path, fields):
            self.assertNotIn("if-none-match", fields["headers"])
            return Response(
                body=b"asset", headers={"ETag": '"a"', "Content-Length": "5"}
            )

        reply = exchange(
            "WAPP",
            Request(method="GET", path="/file", headers={"if-none-match": 'W/"a"'}),
            "/assets",
            post,
        )
        self.assertEqual(
            (reply.status, reply.body, reply.headers), (304, b"", {"ETag": '"a"'})
        )
