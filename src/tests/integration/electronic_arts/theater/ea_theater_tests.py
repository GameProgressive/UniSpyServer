"""Game ownership, routing, admission and datagram compatibility."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.electronic_arts import (
    EaTheaterGames,
    EaTheaterPlayers,
)
from backends.routers.electronic_arts.theater import COMMANDS as Theater_COMMANDS
from frontends.electronic_arts.library.codec import HEADER, decode, encode
from core.contracts.gateway import Request
from core.settings import runtime_options
from tests.integration.support.protocol_helpers import commands_in_session

handle = commands_in_session("Theater", Theater_COMMANDS)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class TheaterTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.host = Request(
            method="TCP",
            path="/server",
            connection_id="host",
            client_ip="192.0.2.10",
            client_port=2010,
        )
        self.client = Request(
            method="TCP",
            path="/client",
            connection_id="join",
            client_ip="192.0.2.11",
            client_port=2011,
        )

    def send(self, request: Request, kind: str, **fields):
        return handle(
            self.db,
            request.model_copy(update={"body": encode(kind, 75, {"TID": 3, **fields})}),
        )

    def create(self):
        packet = self.send(
            self.host,
            "CGAM",
            UGID="a",
            PORT=1234,
            IP="192.0.2.44",
            SECRET="  abc  ",
            NAME='"Example"',
        )
        data = decode(packet.body)
        self.assertEqual(data.get("SECRET"), "abc")
        self.assertEqual(len(data.get("EKEY")), 24)
        self.assertEqual(data.get("JOIN"), "O")
        return data.get("GID")

    def test_datagrams_and_connection(self):
        udp = self.client.model_copy(update={"method": "UDP", "connection_id": ""})
        for req in [udp, self.client]:
            self.assertEqual(
                self.send(req, "PING").body, encode("PING", 75, {"TID": 3})
            )
        echo = decode(self.send(udp, "ECHO", UGID="x", IP="192.0.2.44", UID=7).body)
        self.assertEqual(echo.get("IP"), self.client.client_ip)
        self.assertEqual(echo.get("PORT"), str(self.client.client_port))
        self.assertEqual(echo.get("UID"), "7")
        self.assertFalse(self.send(udp, "CGAM").body)
        self.assertEqual(decode(self.send(self.client, "CONN").body).get("PROT"), "2")
        self.assertEqual(
            decode(self.send(self.client, "USER", CID=12).body).get("CID"), "12"
        )
        self.assertTrue(self.send(self.client, "PING", TID="x" * 129).close)

    def test_host_and_join(self):
        gid = self.create()
        self.assertTrue(self.send(self.client, "UGAM", GID=gid, AP=1).close)
        self.assertFalse(self.send(self.host, "UGAM", GID=gid, AP=2).close)
        game = decode(self.send(self.client, "GDAT", GID=gid).body)
        self.assertEqual(game.get("IP"), self.host.client_ip)
        self.assertEqual(game.get("NAME"), "Example")
        self.assertEqual(game.get("AP"), "2")
        player = {"GID": gid, "UID": "8", "R-INT-IP": "10.1.2.3"}
        self.assertTrue(self.send(self.client, "UPLA", **player).close)
        result = self.send(self.client, "EGAM", **player)
        split = HEADER.unpack_from(result.body)[2]
        self.assertEqual(decode(result.body[:split]).kind, "EGAM")
        second = decode(result.body[split:])
        self.assertEqual(second.kind, "EGEG")
        self.assertEqual(second.get("I"), self.host.client_ip)
        self.assertEqual(second.get("P"), "1234")
        self.assertEqual(second.get("SECRET"), "abc")
        self.assertEqual(len(result.deliveries), 1)
        delivery = result.deliveries[0]
        self.assertEqual(delivery.connection_id, self.host.connection_id)
        push = decode(delivery.body)
        self.assertEqual(push.kind, "EGRQ")
        self.assertEqual(push.get("IP"), self.client.client_ip)
        self.assertEqual(push.get("R-U-accid"), "8")
        self.assertEqual(push.get("INT-IP"), "10.1.2.3")
        stranger = self.client.model_copy(update={"connection_id": "stranger"})
        for kind in ("EGAM", "UPLA", "PENT", "PLVT"):
            self.assertTrue(self.send(stranger, kind, **player).close)
        self.assertEqual(
            decode(self.send(self.host, "PENT", **player).body).get("PID"), "8"
        )
        self.assertFalse(self.send(self.client, "UPLA", **player).close)
        self.assertFalse(self.send(self.client, "PLVT", **player).close)
        self.assertTrue(self.send(self.client, "PLVT", **player).close)

    def test_capacity_and_lease(self):
        gid = self.create()
        self.assertTrue(self.send(self.host, "UGAM", GID=gid, NAME="x" * 8192).close)
        self.assertEqual(
            decode(self.send(self.client, "GDAT", GID=gid).body).get("NAME"), "Example"
        )
        for i in range(16):
            self.assertFalse(self.send(self.client, "EGAM", GID=gid, PID=i).close)
        self.assertTrue(self.send(self.client, "EGAM", GID=gid, PID=17).close)
        self.assertFalse(self.send(self.client, "EGAM", GID=gid, PID=1).close)
        handle(self.db, self.client.model_copy(update={"method": "CLOSE"}))
        self.assertEqual(
            self.db.scalar(sa.select(sa.func.count()).select_from(EaTheaterPlayers)), 0
        )
        self.send(self.client, "EGAM", GID=gid, PID=1)
        self.db.execute(
            sa.update(EaTheaterGames)
            .values({"expires_at": sa.func.now()})
            .execution_options(synchronize_session=False)
        )
        ping = handle(self.db, self.host.model_copy(update={"method": "TICK"}))
        self.assertEqual(decode(ping.body).kind, "PING")
        self.assertTrue(self.send(self.client, "GDAT", GID=gid).close)
        handle(self.db, self.host.model_copy(update={"method": "CLOSE"}))
        self.assertEqual(
            self.db.scalar(sa.select(sa.func.count()).select_from(EaTheaterPlayers)), 0
        )

    def test_game_capacity(self):
        for _ in range(16):
            self.create()
        self.assertTrue(self.send(self.host, "CGAM").close)
        self.assertFalse(self.send(self.client, "CGAM").close)
        for bad in ("", "-1", "1.0", "0" * 36, "9223372036854775808"):
            self.assertTrue(self.send(self.client, "GDAT", GID=bad).close)

    def test_competing_sessions_claim_one_player(self):
        # Separate transactions emulate independent API workers.
        gid = self.create()
        self.db.commit()
        start = Barrier(2)

        def join(owner: str):
            request = self.client.model_copy(
                update={
                    "connection_id": owner,
                    "body": encode("EGAM", 1, {"GID": gid, "PID": "9"}),
                }
            )
            with Session(get_engine()) as db, db.begin():
                start.wait(timeout=5)
                return not handle(db, request).close

        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(join, ["player1", "player2"]))
            self.assertEqual(sum(results), 1)
            owner = self.db.scalar(
                sa.select(EaTheaterPlayers.owner)
                .select_from(EaTheaterPlayers)
                .where(
                    sa.and_(
                        (EaTheaterPlayers.game_id == sa.bindparam("gid")),
                        (EaTheaterPlayers.pid == sa.literal("9")),
                    )
                ),
                {"gid": int(gid)},
            )
            self.assertEqual(owner, "player1" if results[0] else "player2")
        finally:
            handle(self.db, self.host.model_copy(update={"method": "CLOSE"}))
            self.db.commit()
