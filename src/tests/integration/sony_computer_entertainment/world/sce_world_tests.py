"""Synthetic Medius clients exercising the MLS and DME over the same database."""

import time
import unittest
from struct import pack, unpack_from
from unittest.mock import patch

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.sony_computer_entertainment import (
    SceDmeClients,
    SceMasAccounts,
    SceMasSessions,
    SceMlsConnections,
)
from backends.protocols.sony_computer_entertainment.medius import token_hash
from backends.routers.sony_computer_entertainment.dme import COMMANDS as DME_COMMANDS
from backends.routers.sony_computer_entertainment.medius_lobby_server import (
    COMMANDS as MLS_COMMANDS,
)
from core.contracts.gateway import Request
from core.settings import runtime_options
from frontends.sony_computer_entertainment.library.medius.session import key_pair
from frontends.sony_computer_entertainment.library.medius.wire import (
    fixed,
    frame,
    parse,
    rsa_decrypt,
    rsa_encrypt,
    seal,
    unseal,
)
from tests.integration.support.protocol_helpers import commands_in_session

run_mls = commands_in_session("MLS", MLS_COMMANDS)
run_dme = commands_in_session("DME", DME_COMMANDS)


def packets(raw: bytes):
    while raw:
        length = unpack_from("<H", raw, 1)[0] + (7 if raw[0] & 128 else 3)
        yield parse(raw[:length])
        raw = raw[length:]


def wire(user: str, world: int = 0, app: int = 10683) -> bytes:
    return (
        pack("<BBxHI64x", 1, 8, world, app)
        + fixed(f"s-{user}", 17)
        + fixed(f"a-{user}", 17)
    )


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class WorldTests(unittest.TestCase):
    def setUp(self):
        self.db = Session(get_engine())
        self.addCleanup(self.db.close)
        self.keys = {}
        self.users = {}
        self.server, d = key_pair()
        env = patch.dict(
            runtime_options,
            UNISPY_MEDIUS_RSA_N=str(self.server),
            UNISPY_MEDIUS_RSA_D=str(d),
            UNISPY_MLS_CHANNELS="Aquatos:2",
        )
        env.start()
        self.addCleanup(env.stop)
        for name in ("rita", "glen", "otto"):
            account = self.db.scalar(
                pg.insert(SceMasAccounts)
                .values({"username": sa.bindparam("p_user"), "password": "test"})
                .returning(SceMasAccounts.accountid)
                .execution_options(dml_strategy="orm"),
                {"p_user": name},
            )
            self.users[name] = account
            self.db.execute(
                pg.insert(SceMasSessions)
                .values(
                    {
                        "token_hash": sa.bindparam("p_token"),
                        "accountid": sa.bindparam("p_id"),
                        "app_id": 10683,
                        "session_key": sa.bindparam("p_key"),
                        "expires_at": sa.bindparam("p_expiry"),
                    }
                )
                .execution_options(dml_strategy="orm"),
                {
                    "p_token": token_hash(f"a-{name}"),
                    "p_id": account,
                    "p_key": f"s-{name}",
                    "p_expiry": int(time.time()) + 500,
                },
            )
            self.login(name)

    def login(self, user: str, suffix: str = ""):
        def send(data):
            return run_mls(
                self.db,
                Request(method="TCP", connection_id="mls" + user + suffix, body=data),
            )

        n, d = key_pair()
        hello = send(frame(0x24, pack("<2xH", 108)))
        self.assertEqual(parse(hello.body)[0], 0x25)
        exchanged = send(
            frame(0x12, *rsa_encrypt(self.server, n.to_bytes(64, "little")))
        )
        _, raw, digest = parse(exchanged.body)
        peer = rsa_decrypt(n, d, raw, digest)
        result = send(frame(0, *seal(peer, wire(user))))
        responses = list(packets(result.body))
        self.assertEqual([r[0] for r in responses], [20, 7, 26])
        game = unseal(peer, *responses[0][1:])
        self.keys[user] = (peer, game, suffix)
        return result

    def app(self, user, code, data=b"", *, keyed=True, session=None):
        peer, key, suffix = self.keys[user]
        content = pack("<H21s", code, b"msg")
        content += (fixed(session or "s-" + user, 17) + bytes(2)) if keyed else bytes(3)
        result = run_mls(
            self.db,
            Request(
                method="TCP",
                connection_id="mls" + user + suffix,
                body=frame(11, *seal(peer, content + data)),
            ),
        )
        answers = [
            unseal(key, raw, checksum, 1) for _, raw, checksum in packets(result.body)
        ]
        return answers, result

    def test_channel_chat_and_supersession(self):
        listing, _ = self.app("rita", 0x2B01, b"\x01\0")
        self.assertEqual(len(listing[0]), 106)
        self.assertEqual(listing[0][34:41], b"Aquatos")
        channel = unpack_from("<i", listing[0], 30)[0]
        join = pack("<i32x", channel)
        rejected, _ = self.app("glen", 0x2501, join, session="bad")
        self.assertFalse(rejected)
        for user in self.users:
            rows, _ = self.app(user, 0x2501, join)
            self.assertEqual(
                unpack_from("<i", rows[0], 26)[0], -948 if user == "otto" else 0
            )
            self.assertEqual(len(rows[0]), 186)
        players, _ = self.app("rita", 0x2D01, pack("<i", channel))
        self.assertEqual([row[-4] for row in players], [0, 1])
        _, sent = self.app("rita", 0x3B01, pack("<ii64s", 0, 0, b"hello"))
        self.assertEqual([d.connection_id for d in sent.deliveries], ["mlsglen"])
        _, data, checksum = parse(sent.deliveries[0].body)
        forwarded = unseal(self.keys["glen"][1], data, checksum, 1)
        self.assertEqual(forwarded[:2], b"\x01\x3c")
        self.assertEqual(forwarded[66:71], b"hello")
        _, whisper = self.app(
            "rita", 0x3B01, pack("<ii64s", 1, self.users["otto"], b"hi")
        )
        self.assertEqual(whisper.deliveries[0].connection_id, "mlsotto")
        replacement = self.login("glen", "2")
        self.assertTrue(replacement.deliveries[0].close)
        self.app("glen", 0x2501, join)
        run_mls(self.db, Request(method="CLOSE", connection_id="mlsglen"))
        self.assertEqual(len(self.app("rita", 0x2D01, pack("<i", channel))[0]), 2)
        _, closed = self.app("glen", 0x1501)
        self.assertTrue(closed.close)
        self.assertEqual(len(self.app("rita", 0x2D01, pack("<i", channel))[0]), 1)

    def test_chat_scope_and_unreachable_targets(self):
        for mode, target in [(0, 0), (1, -1), (2, self.users["otto"])]:
            _, result = self.app("rita", 0x3B01, pack("<ii64s", mode, target, b"hello"))
            self.assertFalse(result.deliveries)
        self.db.execute(
            sa.update(SceMlsConnections)
            .values({"app_id": (SceMlsConnections.app_id + sa.literal(1))})
            .where(SceMlsConnections.accountid == sa.bindparam("p_id"))
            .execution_options(synchronize_session=False),
            {"p_id": self.users["otto"]},
        )
        _, result = self.app(
            "rita", 0x3B01, pack("<ii64s", 1, self.users["otto"], b"private")
        )
        self.assertFalse(result.deliveries)

    def test_metadata_and_clan(self):
        rows, _ = self.app("glen", 0x8601, keyed=False)
        self.assertEqual(len(rows[0]), 79)
        self.assertIn(b"Medius Lobby", rows[0])
        self.app("glen", 0x5401, pack("<i32s", 10683, b"Hoppers"))
        rows, _ = self.app("glen", 0x7C01)
        self.assertEqual(len(rows[0]), 370)
        self.assertIn(b"Hoppers", rows[0])
        clan_id = unpack_from("<i", rows[0], 30)[0]
        rows, _ = self.app("glen", 0xDA01, pack("<i", clan_id), keyed=False)
        self.assertIn(b"glen", rows[0])

    def game(self) -> int:
        data = pack("<4i64s32s32x6i", 10683, 1, 1, 5, b"dojo", b"psw", 1, 2, 3, 4, 5, 4)
        rows, _ = self.app("rita", 0xF401, data)
        world = unpack_from("<i", rows[0], 30)[0]
        self.assertGreater(world, 0)
        for user, password, status in [
            ("glen", b"wrong", -978),
            ("glen", b"psw", 0),
            ("glen", b"psw", 0),
            ("otto", b"psw", -948),
        ]:
            rows, _ = self.app(user, 0xF301, pack("<ii32si", world, 0, password, 4))
            self.assertEqual(unpack_from("<i", rows[0], 26)[0], status)
            self.assertEqual(len(rows[0]), 190)
        return world

    def tcp(self, user, kind, data=b""):
        return run_dme(
            self.db,
            Request(method="TCP", connection_id="dme" + user, body=frame(kind, data)),
        )

    def test_game_admission_tcp_and_reports(self):
        world = self.game()
        rows, _ = self.app("rita", 0xEA01, keyed=False)
        self.assertEqual(len(rows[0]), 402)
        self.assertIn(b"dojo", rows[0])
        self.assertTrue(self.tcp("otto", 0x15, wire("otto", world)).close)
        self.assertTrue(self.tcp("otto", 0x15, wire("glen", world, 123)).close)
        for user in ("rita", "glen"):
            accepted = self.tcp(user, 0x15, wire(user, world))
            self.assertEqual(
                [tag for tag, _, _ in packets(accepted.body)], [20, 19, 7, 24]
            )
            ready = self.tcp(user, 0x17)
            self.assertEqual([tag for tag, _, _ in packets(ready.body)], [26, 10])
            if user == "glen":
                self.assertEqual(
                    ready.deliveries[0].body,
                    frame(8, pack("<H", 1) + fixed("127.0.0.1", 16) + bytes(64)),
                )
        self.assertEqual(self.tcp("glen", 5, b"ok").body, frame(5, b"ok"))
        for tag, prefix in [(2, b""), (3, b"\x01\0"), (4, b"\x01\x02")]:
            sent = self.tcp("rita", tag, prefix + b"test").deliveries
            self.assertEqual(
                [(d.connection_id, d.body) for d in sent],
                [("dmeglen", frame(3, b"\0\0test"))],
            )
        self.tcp("glen", 13, b"\x04")
        self.assertFalse(self.tcp("rita", 2, b"no").deliveries)
        self.assertEqual(parse(self.tcp("glen", 1).deliveries[0].body)[0], 9)
        for user in ("glen", "rita"):
            peer = self.keys[user][0]
            payload = pack("<H17s3xii352xi", 1, f"s-{user}".encode(), world, 0, 3)
            run_mls(
                self.db,
                Request(
                    method="TCP",
                    connection_id="mls" + user,
                    body=frame(11, *seal(peer, payload)),
                ),
            )
            rows, _ = self.app("rita", 0xEA01, keyed=False)
            self.assertEqual(b"dojo" in rows[0], user == "glen")

    def test_udp_binding_relay_and_nat(self):
        def udp(port, data, path="/dme", ip="127.0.0.1"):
            return run_dme(
                self.db,
                Request(
                    method="UDP",
                    path=path,
                    client_port=port,
                    client_ip=ip,
                    server_port=10079,
                    body=data,
                ),
            )

        self.assertEqual(
            udp(6001, bytes(4), "/nat").body, pack(">IH", 0x7F000001, 6001)
        )
        self.assertFalse(udp(6001, b"\0\0\0\xd4", "/nat").body)
        world = self.game()
        for slot, user in enumerate(("rita", "glen")):
            self.tcp(user, 0x15, wire(user, world))
            self.tcp(user, 0x17)
            join = frame(0x16, pack("<3xHI6xH", world, 10683, slot))
            self.assertFalse(udp(6000 + slot, join + b"\x00").body)
            self.assertFalse(udp(6000 + slot, join, ip="127.0.0.2").body)
            if slot:
                self.assertFalse(udp(6000, join).body)
            self.assertEqual(parse(udp(6000 + slot, join).body)[0], 25)
        data = frame(2, b"hello")
        self.assertFalse(udp(6002, data).deliveries)
        sent = udp(6000, data).deliveries[0]
        self.assertEqual(
            (sent.host, sent.port, sent.source_port, sent.body),
            ("127.0.0.1", 6001, 10079, frame(3, b"\0\0hello")),
        )

    def test_reference_list_sizes_and_clan_collision(self):
        for code, target, size in [
            (0xEA01, 0xEB01, 402),
            (0xD601, 0xD701, 210),
            (0x0F04, 0xF001, 474),
            (0xD201, 0xD301, 74),
            (0x6401, 0x6501, 282),
        ]:
            rows, _ = self.app("rita", code, keyed=False)
            self.assertEqual(len(rows), 1)
            self.assertEqual(len(rows[0]), size)
            self.assertEqual(rows[0][:2], pack("<H", target))
            self.assertEqual(rows[0][-4:], pack("<i", 1))
        for status in (0, -992):
            rows, _ = self.app("rita", 0x5401, pack("<i32s", 10683, b"foxes"))
            self.assertEqual(unpack_from("<i", rows[0], 26)[0], status)

    def test_encrypted_mgcl_tcp_ready_and_revocation(self):
        world = self.game()
        n, d = key_pair()

        def send(packet):
            return run_dme(
                self.db, Request(method="TCP", connection_id="dmerita", body=packet)
            )

        ch = send(frame(0x12, *rsa_encrypt(self.server, n.to_bytes(64, "little"))))
        peer = rsa_decrypt(n, d, *parse(ch.body)[1:])
        connect = send(frame(0x15, *seal(peer, wire("rita", world))))
        flight = list(packets(connect.body))
        self.assertEqual([r[0] for r in flight], [20, 7, 24])
        game = unseal(peer, *flight[0][1:])
        ready = send(frame(0x21, *seal(peer, bytes([0, 15]))))
        self.assertEqual([tag for tag, _, _ in packets(ready.body)], [0x26, 0x18])
        for code, size in ((0x303, 58), (0x103, 78)):
            msg = pack("<H21s", code, b"reference").ljust(size, b"\0")
            response = send(frame(11, *seal(peer, msg)))
            _, data, check = parse(response.body)
            decoded = unseal(game, data, check, 1)
            self.assertEqual(len(decoded), 185)
            self.assertEqual(decoded[:2], pack("<H", code + 256))
            self.assertEqual(decoded[149:166], fixed("s-rita", 17))
        self.assertTrue(
            self.db.scalar(
                sa.select(
                    sa.and_(
                        SceDmeClients.ready,
                        SceDmeClients.server_session,
                        SceDmeClients.server_authenticated,
                    )
                )
                .select_from(SceDmeClients)
                .where(SceDmeClients.connection_id == sa.literal("dmerita"))
            )
        )
        end = send(frame(11, *seal(peer, pack("<H21x", 0x0503))))
        self.assertFalse(end.body)
        self.assertFalse(
            self.db.scalar(
                sa.select(
                    sa.or_(
                        SceDmeClients.server_session, SceDmeClients.server_authenticated
                    )
                )
                .select_from(SceDmeClients)
                .where(SceDmeClients.connection_id == sa.literal("dmerita"))
            )
        )
        self.db.execute(
            sa.delete(SceMasSessions)
            .where(SceMasSessions.accountid == sa.bindparam("id"))
            .execution_options(synchronize_session=False),
            {"id": self.users["rita"]},
        )
        self.assertTrue(send(frame(5, *seal(peer, b"late"))).close)
