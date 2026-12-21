"""BioWare master protocol tests with independent NWN password proof vectors."""

import hashlib
import struct
from unittest import TestCase, skipUnless
from unittest.mock import patch

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.bioware import (
    BiowareBiomasterAccounts,
    BiowareBiomasterAvailability,
    BiowareBiomasterBuddies,
    BiowareBiomasterCdkeys,
    BiowareBiomasterPresence,
    BiowareBiomasterServers,
)
from backends.protocols.bioware.neverwinter_nights_master.handlers import (
    NWMasterHandler,
)
from backends.protocols.bioware.neverwinter_nights_master.requests import (
    NWMasterRequest,
)
from core.contracts.gateway import Request, Response
from core.settings import runtime_options
from tests.integration.support.protocol_helpers import in_session

handle = in_session(NWMasterHandler, NWMasterRequest)


def word(value: int) -> bytes:
    return value.to_bytes(2, "little")


def field(value: bytes) -> bytes:
    return word(len(value)) + value


def send(db: Session, packet: bytes, port: int = 5120, local: int = 5121) -> Response:
    return handle(
        db,
        Request(
            method="UDP",
            path="/nwmaster",
            client_ip="192.0.2.1",
            client_port=port,
            server_port=local,
            body=packet,
        ),
    )


def create(public: bytes, digest: bytes, email: bytes = b"nwn@example.test") -> bytes:
    # Decode the client's 16-word public key and build a legal 15-word proof.
    e, *words = struct.unpack("<17I", public)
    n = sum(word << (32 * i) for i, word in enumerate(reversed(words)))
    chunks = [int(digest[i : i + 4], 16) for i in range(0, 32, 4)]
    m = int.from_bytes(
        struct.pack(">15I", 0x08000001, 23, 42, 97, *chunks, 6, 7, 8), "big"
    )
    cipher = pow(m, e, n)
    proof = b"".join(
        ((cipher >> (32 * i)) & 0xFFFFFFFF).to_bytes(4, "little")
        for i in range(15, -1, -1)
    )
    return (
        b"BMCC\x00\x14"
        + field(b"Spy")
        + field(email)
        + field(proof)
        + field(b"\x80" * 32)
    )


def login(digest: bytes) -> bytes:
    salt = bytes(range(32))
    proof = hashlib.md5(digest + salt, usedforsecurity=False).hexdigest().encode()
    return (
        b"BMPA\x00\x14" + field(salt) + field(b"Spy") + field(proof) + b"\x00\x00W\x01"
    )


def validation(
    player: bytes = b"Spy", keys: tuple[bytes, ...] = (b"TESTKEY1",)
) -> bytes:
    entries = b"".join(field(key) + field(b"0" * 32) for key in keys)
    return (
        b"BMAU"
        + word(5000)
        + word(1)
        + b"\xc0\x00\x02\x08"
        + word(5555)
        + field(b"\x11" * 32)
        + word(len(keys))
        + entries
        + field(player)
    )


class CodecTests(TestCase):
    def test_login_challenge(self):
        with Session() as db:
            for packet in (b"BMMA\x00\x14", b"BMMA\x00\x14\x00\x00"):
                result = send(db, packet).body
                self.assertEqual(result[:8], b"BMDA\x01\x00\x08\x00")
                self.assertEqual(result[6:16], result[16:])
                self.assertTrue(result[8:16].isalnum())

    def test_server_replies_unknown_and_malformed_packets_are_dropped(self):
        with Session() as db:
            for bad in [
                b"",
                b"ok",
                b"BMST\x00",
                b"BMMA\x00",
                b"BMRA\x00\x14\x00\x00\x01",
                b"BMSR\0\0",
                b"BMPR\x03\x00Spy\0\0",
                b"BMZZ",
                b"BMAU" + bytes(12) + b"\xff\xff",
                b"BMDC\0\0\xff\xff",
                b"BMDC\0\0\x01\0\xff\xff",
                b"BMCA\0\0\x03\0A\0B",
            ]:
                self.assertEqual(send(db, bad), Response(), bad)


@skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class MasterTests(TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.enterContext(
            patch.dict(
                runtime_options,
                UNISPY_NWMASTER_ACCOUNTS="",
                UNISPY_NWMASTER_GAME_VERSION="1.69",
                UNISPY_NWMASTER_MOTD="Welcome",
            )
        )

    def packet(self, packet: bytes, port: int = 5120) -> bytes:
        return send(self.db, packet, port).body

    def test_legacy_account_round_trip_and_retry(self):
        name = b"BMCA\x00\x14\x03\x00Spy"
        available = self.packet(name)
        self.assertEqual(available[:13], b"BMCB\x03\x00Spy\0\0\x44\0")
        self.assertEqual(len(available), 81)
        self.assertFalse(
            self.db.scalar(
                sa.select(sa.func.count()).select_from(BiowareBiomasterAccounts)
            )
        )
        public = available[13:]
        digest = b"fedcba98765432100123456789abcdef"
        self.enterContext(
            patch(
                "frontends.verification.local.credential", return_value=digest.decode()
            )
        )
        created = create(public, digest)
        for port in (6121, 5121):
            self.assertEqual(
                send(self.db, created, local=port).body, b"BMCD\x03\0Spy\0\0"
            )
        for changed in [
            create(public, b"0" * 32),
            create(public, digest, b"other@example.test"),
        ]:
            self.assertEqual(self.packet(changed), b"BMCD\x03\0Spy\x82\0")
        self.assertEqual(self.packet(name), b"BMCB\x03\0Spy\x02\0")
        self.assertEqual(self.packet(login(b"0" * 32)), b"BMPR\x03\0Spy\x01\0")
        reply = send(self.db, login(digest), local=6121)
        self.assertEqual(reply.body, b"BMPR\x03\0Spy\0\0")
        self.assertEqual(
            [item.body for item in reply.deliveries],
            [b"BMRB\0\x14\x04\0" + b"1.69", b"BMMB\x07\0Welcome"],
        )
        self.assertTrue(
            all(
                (item.host, item.port, item.source_port) == ("192.0.2.1", 5120, 6121)
                for item in reply.deliveries
            )
        )

    def test_malformed_proof_never_creates_an_account(self):
        for proof in [bytes(64), b"\xff" * 64, b"invalid", b""]:
            packet = b"BMCC\0\x14" + field(b"Spy") + field(b"") + field(proof)
            self.assertEqual(self.packet(packet), b"BMCD\x03\0Spy\x01\0")
        self.assertEqual(self.packet(login(b"0" * 32)), b"BMPR\x03\0Spy\x01\0")

    @patch.dict(
        runtime_options,
        UNISPY_NWMASTER_ACCOUNTS="Spy:" + "0" * 32,
        UNISPY_NWMASTER_MOTD="",
    )
    def test_seeded_login(self):
        self.enterContext(
            patch("frontends.verification.local.credential", return_value="0" * 32)
        )
        reply = send(self.db, login(b"0" * 32))
        self.assertEqual(reply.body, b"BMPR\x03\0Spy\0\0")
        self.assertEqual(len(reply.deliveries), 1)

    def test_registration_module_status_heartbeat_and_shutdown(self):
        self.assertEqual(self.packet(b"BMST\x01\x14"), b"BMSR\0\0")
        for packet in [
            b"BMSUW\x03\x45\0\0\0\x01\0\x03",
            b"BMMO\x02" + field(b"Test"),
            b"BMHB",
        ]:
            self.assertFalse(self.packet(packet))
        row = self.db.execute(
            sa.select(
                BiowareBiomasterServers.lport,
                BiowareBiomasterServers.platform,
                BiowareBiomasterServers.gametype,
                BiowareBiomasterServers.build,
                BiowareBiomasterServers.gamespy,
                BiowareBiomasterServers.expansion,
                BiowareBiomasterServers.modulename,
            ).select_from(BiowareBiomasterServers)
        ).one()
        self.assertEqual(tuple(row), (5121, 87, 3, 69, 1, 2, "Test"))
        self.packet(validation())
        self.packet(b"BMDC\0\x14\0\0")
        self.assertFalse(
            self.db.scalar(
                sa.select(sa.func.count()).select_from(BiowareBiomasterServers)
            )
        )
        self.assertFalse(
            self.db.scalar(
                sa.select(sa.func.count()).select_from(BiowareBiomasterPresence)
            )
        )

    def test_public_key_order_and_ban(self):
        keys = (b"TESTKEY1", b"TESTKEY2", b"TESTKEY3", b"TESTKEY4")
        results = b"".join(field(key) + word(0) + word(i) for i, key in enumerate(keys))
        self.assertEqual(
            self.packet(validation(keys=keys)), b"BMAR" + word(4) + results
        )
        self.db.execute(
            sa.update(BiowareBiomasterCdkeys)
            .values({"status": "banned"})
            .where(BiowareBiomasterCdkeys.publickey == sa.literal("TESTKEY1"))
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(
            self.packet(validation(b"Other")), b"BMAR\x01\0\x08\0TESTKEY1\x01\0\0\0"
        )
        self.assertEqual(
            self.db.scalar(
                sa.select(BiowareBiomasterCdkeys.first_account)
                .select_from(BiowareBiomasterCdkeys)
                .where(BiowareBiomasterCdkeys.publickey == sa.literal("TESTKEY1"))
            ),
            "Spy",
        )

    def test_buddy_presence_uses_sender_address_and_registered_port(self):
        account = b"\0\x14" + field(b"Player")
        pair = account + field(b"Spy")
        start = b"BMBF\0\0\x01\0" + field(b"Spy")
        for _ in range(2):
            self.assertEqual(
                self.packet(b"BMBA" + pair), b"BMBB" + field(b"Player") + word(0)
            )
        self.assertEqual(self.packet(b"BMBE" + account), start + bytes(6))
        self.packet(b"BMST" + word(5121))
        self.packet(validation())
        online = start + b"\x01\x02\0\xc0" + word(5121)
        self.assertEqual(self.packet(b"BMBE" + account), online)
        left = b"BMDC\0\x14" + word(1) + word(1) + field(b"TESTKEY1")
        self.packet(left, port=6000)
        self.assertEqual(self.packet(b"BMBE" + account), online)
        self.packet(left)
        self.assertEqual(self.packet(b"BMBE" + account), start + bytes(6))
        self.assertEqual(
            self.packet(b"BMBC" + pair), b"BMBD" + field(b"Player") + word(0)
        )
        self.assertEqual(self.packet(b"BMBE" + account), b"BMBF" + bytes(4))

    def test_buddy_list_budget(self):
        n_ref = (
            sa.func.generate_series(sa.literal(0), sa.literal(1636))
            .table_valued("n")
            .render_derived()
        )
        self.db.execute(
            pg.insert(BiowareBiomasterBuddies)
            .from_select(
                ["account", "buddy"],
                sa.select(
                    sa.literal("Spy"),
                    sa.func.lpad(
                        sa.cast(n_ref.c.n, sa.Text), sa.literal(32), sa.literal("0")
                    ),
                ).select_from(n_ref),
                include_defaults=False,
            )
            .execution_options(dml_strategy="orm")
        )
        add = b"BMBA\0\x14" + field(b"Spy")
        for _ in range(2):
            self.assertEqual(self.packet(add + field(b"last-buddy!"))[-2:], word(0))
        self.assertEqual(self.packet(add + field(b"new"))[-2:], word(1))
        self.assertEqual(len(self.packet(b"BMBE\0\x14" + field(b"Spy"))), 65507)

    @patch.dict(
        runtime_options,
        UNISPY_NWMASTER_MAX_SERVERS="1",
        UNISPY_NWMASTER_MAX_PRESENCE="1",
    )
    def test_capacity_recovery_after_expiry(self):
        start = b"BMST" + word(5121)
        self.assertTrue(self.packet(start))
        self.assertFalse(self.packet(start, port=6000))
        self.assertTrue(self.packet(validation()))
        self.assertFalse(self.packet(validation(b"Other"), port=6000))
        self.db.execute(
            sa.update(BiowareBiomasterServers)
            .values(
                {
                    "expires_at": (
                        sa.func.now() - sa.cast(sa.literal("1 second"), pg.INTERVAL)
                    )
                }
            )
            .execution_options(synchronize_session=False)
        )
        self.assertTrue(self.packet(validation(b"Other"), port=6000))
        self.db.execute(
            sa.update(BiowareBiomasterPresence)
            .values(
                {
                    "expires_at": (
                        sa.func.now() - sa.cast(sa.literal("1 second"), pg.INTERVAL)
                    )
                }
            )
            .execution_options(synchronize_session=False)
        )
        self.assertTrue(self.packet(start, port=6000))
        self.assertFalse(
            self.db.scalar(
                sa.select(sa.func.count()).select_from(BiowareBiomasterPresence)
            )
        )

    @patch.dict(runtime_options, UNISPY_NWMASTER_MAX_AVAILABILITIES="1")
    def test_availability_expiry_and_limits(self):
        a = b"\0\x14" + field(b"Spy")
        b = b"\0\x14" + field(b"Other")
        self.assertEqual(self.packet(b"BMFG" + a + word(7)), b"BMBH\0\0")
        self.assertEqual(self.packet(b"BMBI" + a), b"BMBJ\0\0\x07\0")
        self.assertEqual(self.packet(b"BMFG" + b + word(4)), b"BMBH\x01\0")
        self.db.execute(
            sa.update(BiowareBiomasterAvailability)
            .values({"expires_at": sa.func.now()})
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(self.packet(b"BMBI" + a), b"BMBJ" + bytes(4))
        self.assertEqual(self.packet(b"BMFG" + b + word(4)), b"BMBH\0\0")
