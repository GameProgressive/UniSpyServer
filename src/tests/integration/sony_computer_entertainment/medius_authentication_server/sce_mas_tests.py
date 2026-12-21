from frontends.library.passwords import derive

"""MAS session handoff over the encrypted gateway protocol."""

import unittest
from struct import pack, unpack_from
from unittest.mock import patch
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.sony_computer_entertainment import (
    SceMasSessions,
)
from backends.protocols.sony_computer_entertainment import medius
from backends.routers.sony_computer_entertainment.medius_authentication_server import (
    COMMANDS as MAS_COMMANDS,
)
from backends.routers.sony_computer_entertainment.medius_lobby_server import (
    COMMANDS as MLS_COMMANDS,
)
from core.contracts.gateway import Request
from core.settings import runtime_options
from frontends.sony_computer_entertainment.library.medius.session import key_pair
from frontends.sony_computer_entertainment.library.medius.wire import (
    cstr,
    frame,
    parse,
    rsa_decrypt,
    rsa_encrypt,
    seal,
    unseal,
)
from tests.integration.support.protocol_helpers import commands_in_session

run_mas = commands_in_session("MAS", MAS_COMMANDS)
run_mls = commands_in_session("MLS", MLS_COMMANDS)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL only"
)
class LoginTests(unittest.TestCase):
    def setUp(self):
        self.db = Session(get_engine())
        self.addCleanup(self.db.close)
        self.cid = uuid4().hex
        self.name = self.cid[:12].encode()
        self.mid = b"request-id".ljust(21, b"\0")
        server, d = key_pair()
        client, secret = key_pair()
        self.assertEqual(
            self.send(frame(0x24, pack("<2xH", 108))),
            frame(0x25, pack("<HH4x", 108, 1)),
        )
        with patch.dict(
            runtime_options, UNISPY_MEDIUS_RSA_N=str(server), UNISPY_MEDIUS_RSA_D=str(d)
        ):
            tag, data, digest = parse(
                self.send(
                    frame(0x12, *rsa_encrypt(server, client.to_bytes(64, "little")))
                )
            )
        self.assertEqual(tag, 0x13)
        self.peer = rsa_decrypt(client, secret, data, digest)
        flight = self.send(frame(0, *seal(self.peer, pack("<BB3xI64x", 1, 8, 10684))))
        self.assertEqual(len(flight), 110)
        tag, data, digest = parse(flight[:71])
        self.assertEqual(tag, 0x14)
        self.game = unseal(self.peer, data, digest)
        self.assertEqual(
            unseal(self.peer, *parse(flight[71:101])[1:])[:3], b"\x01\x08\x10"
        )
        self.assertEqual(unseal(self.peer, *parse(flight[101:])[1:]), b"\x01\0")

    def send(self, packet: bytes):
        return run_mas(
            self.db, Request(method="TCP", connection_id=self.cid, body=packet)
        ).body

    def app(self, tag: int, body: bytes, status: int = 0) -> bytes:
        packet = frame(11, *seal(self.peer, pack("<H", tag) + self.mid + body))
        reply, data, digest = parse(self.send(packet))
        self.assertEqual(reply, 10)
        msg = unseal(self.game, data, digest, 1)
        self.assertEqual(msg[:23], pack("<H", tag + 256) + self.mid)
        self.assertEqual(unpack_from("<i", msg, 26)[0], status)
        return msg

    def test_registration_login_logout(self):
        self.assertEqual(self.send(frame(5, b"echo")), frame(5, b"echo"))
        begin = self.app(0x301, bytes(7))
        key = begin[30:47]
        registration = pack("<17s2xi32s32s", key, 1, self.name, b"example")
        account = unpack_from("<i", self.app(0x901, registration), 30)[0]
        self.app(0x901, registration, -999)
        self.app(0x701, pack("<17s32s32s", key, self.name, b"wrong"), -978)
        msg = self.app(0x701, pack("<17s32s32s", key, self.name, b"example"))
        self.assertEqual(len(msg), 198)
        self.assertEqual(msg[162:179], key)
        token = cstr(msg[179:196])
        self.assertTrue(token)
        self.assertIsNone(medius.authenticate(self.db, 10724, cstr(key), token))
        self.assertIsNone(medius.authenticate(self.db, 10684, "wrong", token))
        self.app(0x1501, bytes(17), -993)
        self.assertEqual(medius.authenticate(self.db, 10684, cstr(key), token), account)
        self.app(0x1501, key)
        self.assertIsNone(medius.authenticate(self.db, 10684, cstr(key), token))
        self.app(0x501, key)
        self.app(0x701, pack("<17s32s32s", key, self.name, b"example"), -993)

    def test_auto_creation_then_disconnect_does_not_revoke(self):
        key = self.app(0x301, bytes(7))[30:47]
        login = pack("<17s32s32s", key, self.name, b"example")
        with patch.dict(runtime_options, UNISPY_MAS_AUTO_CREATE_ACCOUNTS="false"):
            self.app(0x701, login, -998)
        with patch.dict(runtime_options, UNISPY_MAS_AUTO_CREATE_ACCOUNTS="true"):
            msg = self.app(0x701, login)
        self.app(0x701, login, -997)
        token = cstr(msg[179:196])
        self.send(frame(1, b""))
        self.assertIsNone(medius.load_by_id(self.db, self.cid, "mas"))
        self.assertIsNotNone(medius.authenticate(self.db, 10684, cstr(key), token))
        self.db.execute(
            sa.update(SceMasSessions)
            .values({"expires_at": 0})
            .where(SceMasSessions.token_hash == sa.bindparam("p_token"))
            .execution_options(synchronize_session=False),
            {"p_token": medius.token_hash(token)},
        )
        self.assertIsNone(medius.authenticate(self.db, 10684, cstr(key), token))

    def test_handoff_to_uya_mls(self):
        key = self.app(0x301, bytes(7))[30:47]
        self.app(0x901, pack("<17s2xi32s32s", key, 1, self.name, b"example"))
        login = self.app(0x701, pack("<17s32s32s", key, self.name, b"example"))
        self.send(frame(1, b""))

        def lobby(packet: bytes):
            return run_mls(
                self.db, Request(method="TCP", connection_id="lobby", body=packet)
            )

        connect = pack("<BB3xI64x", 1, 8, 10684) + key
        self.assertTrue(lobby(frame(0, connect + bytes(17))).close)
        received = lobby(frame(0, connect + login[179:196]))
        self.assertEqual(parse(received.body[:26])[0], 7)
        self.assertEqual(received.body[26:], frame(26, b"\x01\x00"))
        self.assertEqual(lobby(frame(5, b"hello")).body, frame(5, b"hello"))
        medius.revoke(self.db, cstr(login[179:196]))
        self.assertTrue(lobby(frame(5, b"ping")).close)

    def test_configured_account(self):
        key = self.app(0x301, bytes(7))[30:47]
        with patch.dict(
            runtime_options,
            UNISPY_MAS_USERS=self.name.decode() + ":" + derive(b"sample").hex(),
            UNISPY_MAS_AUTO_CREATE_ACCOUNTS="false",
        ):
            self.app(0x901, pack("<17s2xi32s32s", key, 1, self.name, b"other"), -999)
            self.app(0x701, pack("<17s32s32s", key, self.name, b"other"), -978)
            self.app(0x701, pack("<17s32s32s", key, self.name, b"sample"))

    def test_plain_app_rejected(self):
        self.send(frame(11, b"login"))
        self.assertIsNone(medius.load_by_id(self.db, self.cid, "mas"))
