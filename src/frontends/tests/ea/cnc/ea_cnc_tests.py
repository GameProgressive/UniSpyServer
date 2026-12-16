import asyncio
import os
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.protocols.ea.cnc.handlers import CNCOnlineHandler
from backends.protocols.ea.cnc.requests import CNCOnlineRequest
from backends.protocols.ea.mangler.handlers import CNCManglerHandler
from backends.protocols.ea.mangler.requests import CNCManglerRequest
from core.contracts.gateway import Request
from frontends.ea.matchbot.client import Config, Connection, peer_user, run
from frontends.ea.matchbot.matchmaking import Matchmaker
from frontends.ea.protocols.cnc.contracts import wire as cnc
from frontends.ea.protocols.mangler.contracts import wire as mangler
from frontends.gamespy.library.encryption.gs_encryption import ChatCrypt
from frontends.tests.support.protocol_helpers import in_session

run_cnc = in_session(CNCOnlineHandler, CNCOnlineRequest)
run_mangler = in_session(CNCManglerHandler, CNCManglerRequest)
"""C&C wire fixtures and MatchBot encrypted loopback exchange."""


CINFO = (
    r"\CINFO\Widen\30\LadID\0\LadPass\0\PointsMin\80\PointsMax\120\Points\1000"
    r"\Discons\0\DisconMax\2\NumPlayers\2\Pings\0a14\IP\-1062731718\Side\-1"
    r"\Color\-1\NAT\2\EXE\-1\INI\123\Maps\101"
)
RA3 = (
    r"\CINFO\LadID\1\LadRank\12\Points\1000\PointRange\100\NumPlayers\2\IP\3232235578"
    r"\Side\-1\Color\-1\NAT\2\EXE\-1\INI\123\CMD\456\Broadcast\0\Maps\101"
)
BODY = (
    b"seed=-1,slotNum=0,sawDesync=0,sawGameEnd=1,winningTeam=0,disconEnd=0,"
    b"duration=900,numPlayers=1,isQM=1,map=maps/test,ladderIP=127.0.0.1,ladderPort=4325,"
    b"player0=Jos\xe9,side0=America,playerID0=0,locale0=0,unitsKilled0=0,unitsLost0=0,"
    b"unitsBuilt0=0,buildingsKilled0=0,buildingsLost0=0,buildingsBuilt0=0,fps0=0,"
    b"cash0=0,capturedTech0=0,discon0=0"
)


def report(body: bytes) -> bytes:
    return body + b",size=%010d" % (len(body) + 16)


class WireTests(TestCase):
    def test_reports(self):
        for raw in [BODY, BODY + b",team0=1"]:
            self.assertTrue(cnc.valid_report(report(raw)))
        for raw in [
            BODY + b",team0=bad",
            BODY + b",seed=2",
            BODY.replace(b"Players=1", b"Players=9"),
            BODY + b"\n",
        ]:
            self.assertFalse(cnc.valid_report(report(raw)))
        self.assertFalse(cnc.valid_report(report(BODY)[:-1]))

    def test_mangler(self):
        packet = bytes.fromhex("003d5af04753000744446d60444444440c014444")

        def send(data: bytes):
            with Session() as db:
                return run_mangler(
                    db,
                    Request(
                        method="UDP",
                        body=data,
                        client_ip="203.0.113.7",
                        client_port=40000,
                        server_port=4321,
                    ),
                ).deliveries

        replies = send(packet)
        self.assertEqual(
            [(r.source_port, r.host, r.port) for r in replies],
            [(4321 + i, "203.0.113.7", 40000 + i) for i in range(4)],
        )
        body = replies[0].body
        self.assertEqual(body[8:17], bytes.fromhex("9c406d60cb0071072c"))
        self.assertEqual(body[:4], mangler.checksum(body[4:]))
        for bad in [packet[:-1], body, packet[:7] + b"x" + packet[8:]]:
            self.assertFalse(send(bad))
        from unittest.mock import Mock

        from frontends.tests.support.replay import adapted

        post = Mock()
        rejected = adapted(
            "CNCMangler", Request(method="UDP", body=packet + b"X"), post
        )
        self.assertEqual(rejected.status, 413)
        post.assert_not_called()
        single = packet[4:16] + b"\x2b\x00" + packet[18:]
        self.assertEqual(len(send(mangler.checksum(single) + single)), 1)


@skipUnless(os.getenv("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL")
class OnlineTests(TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))

    def test_content_and_count(self):
        config = b"# published configuration\n" * 5
        modified = "Thu, 01 Jan 1970 00:00:00 GMT"
        for path, body in [
            ("servserv/GeneralsZH/config.txt", config),
            ("ccgenzh/count.txt", b"\\count\\12\n"),
            ("servserv/generals/config.txt", b"short"),
        ]:
            self.db.execute(
                text(
                    "INSERT INTO ea.cnc_content(path,body,last_modified) VALUES(:path,:body,:stamp)"
                ),
                {"path": path, "body": body, "stamp": modified},
            )
        req = Request(method="GET", path="/servserv/GeneralsZH/config.txt")
        self.assertEqual(run_cnc(self.db, req).body, config)
        req.method = "HEAD"
        resp = run_cnc(self.db, req)
        self.assertEqual(resp.body, b"")
        self.assertEqual(resp.headers["Last-Modified"], modified)
        self.assertEqual(resp.headers["Content-Length"], str(len(config)))
        req.method = "GET"
        req.path = "/servserv/generals/config.txt"
        self.assertEqual(run_cnc(self.db, req).status, 503)
        for path in [
            "/servserv/GeneralsZH/%2e%2e",
            "/ccgenzh/count.txt",
            "/servserv/GeneralsZH/other.txt",
        ]:
            req.path = path
            self.assertEqual(run_cnc(self.db, req).status, 404)
        req.path = "/software/launch/arcadecount2.dll"
        req.query = "svcname=ccgenzh"
        self.assertEqual(run_cnc(self.db, req).body, b"\\count\\12\n")
        req.query += "&svcname=ccgenzh"
        self.assertEqual(run_cnc(self.db, req).status, 400)

    @patch.dict(os.environ, UNISPY_CNC_ONLINE_LADDER_GAME="ccgenzh")
    def test_persist_valid_bytes_only(self):
        request = Request(
            method="TCP", path="/ladder", client_ip="192.0.2.199", body=report(BODY)
        )
        self.assertTrue(run_cnc(self.db, request).close)
        request.body = request.body[:-1]
        self.assertEqual(run_cnc(self.db, request).status, 400)
        rows = self.db.execute(
            text(
                "SELECT gamename,body FROM ea.cnc_ladder_reports WHERE source_ip='192.0.2.199'"
            )
        ).all()
        self.assertEqual(rows, [("ccgenzh", report(BODY))])


class MatchTests(TestCase):
    def test_generals_invalid_requests(self):
        matcher = Matchmaker("ccgenerals")
        self.assertIsNone(matcher.message("Alice", CINFO, 0))
        matcher.join("Alice")
        for invalid in (
            CINFO + r"\IP\123",
            CINFO + r"\Unknown\1",
            CINFO.replace("1062731718", "1"),
            CINFO + "\r\nQUIT",
        ):
            self.assertEqual(matcher.message("Alice", invalid, 0), "MBOT:BADCINFO")
        self.assertEqual(
            matcher.message("Alice", CINFO.replace("0a14", "ZZ"), 0), "MBOT:BADPINGS"
        )
        self.assertEqual(
            matcher.message("Alice", CINFO.replace("101", "000"), 0), "MBOT:BADMAPS"
        )

    def test_queue_order_widen_and_map_intersection(self):
        for num in [2, 4, 6, 8]:
            matcher = Matchmaker("ccgenzh")
            for i in range(num):
                nick = f"Player{i}"
                matcher.join(nick)
                request = CINFO.replace(r"NumPlayers\2", f"NumPlayers\\{num}")
                if i == 0:
                    request = request.replace("1000", "1500").replace("101", "001")
                self.assertEqual(
                    matcher.message(nick, request, i), f"MBOT:WORKING {i + 1}"
                )
            self.assertEqual(
                matcher.pool_sizes()[0], ("Player0", f"MBOT:POOLSIZE {num}")
            )
            self.assertFalse(matcher.matches(29))
            replies = matcher.matches(30 + num)
            self.assertEqual(len(replies), num)
            self.assertEqual(len({msg for _, msg in replies}), 1)
            self.assertRegex(
                replies[0][1], r"^MBOT:MATCHED 2 \d+ Player0 3232235578 -1 -1 2 "
            )
            self.assertFalse(matcher.matches(60))
            self.assertEqual(
                matcher.message("PLAYER0", CINFO, 60), "MBOT:CANTSENDCINFONOW"
            )
            matcher.leave("Player0")
            matcher.join("Player0")
            self.assertEqual(matcher.message("Player0", CINFO, 60), "MBOT:WORKING 1")

    def test_mutual_ping_and_disconnect_limits(self):
        for other in (
            CINFO.replace("0a14", "1414"),
            CINFO.replace(r"Discons\0", r"Discons\3"),
        ):
            matcher = Matchmaker("ccgenerals")
            matcher.join("Alice")
            matcher.join("Bob")
            matcher.message("Alice", CINFO + r"\PingMax\15", 0)
            matcher.message("Bob", other, 0)
            self.assertFalse(matcher.matches(1))
            self.assertFalse(matcher.matches(2))
            matcher.message("Alice", r"\WIDEN", 3)
            self.assertEqual(len(matcher.matches(3)), 2)

    def test_ra3_solo_and_rating(self):
        matcher = Matchmaker("redalert3pc")
        matcher.join("Alice")
        matcher.join("Bob")
        for bad in (
            RA3 + r"\teammate1\Bob",
            RA3.replace(r"NumPlayers\2", r"NumPlayers\4"),
            RA3.replace(r"\EXE\-1", ""),
            RA3.replace("1000", "-2"),
        ):
            self.assertEqual(matcher.message("Alice", bad, 0), "MBOT:BADCINFO")
        matcher.message("Alice", RA3, 0)
        matcher.message("Bob", RA3.replace("1000", "-1"), 1)
        self.assertEqual(matcher.message("Alice", r"\WIDEN", 2), "MBOT:WIDENINGSEARCH")
        self.assertFalse(matcher.matches(2))
        matcher.message("Bob", r"\WIDEN", 2)
        replies = matcher.matches(3)
        self.assertEqual(replies[0][1], replies[1][1])
        self.assertIn(
            " 0 Alice 3232235578 -1 -1 2 1000 12 -1 Bob 3232235578 -1 -1 2 -1 12 -1",
            replies[0][1],
        )

    def test_widen_does_not_merge_incompatible_pools(self):
        for bad in [
            RA3.replace("456", "457"),
            RA3.replace("101", "010"),
            RA3.replace("123", "122"),
        ]:
            matcher = Matchmaker("redalert3pc")
            for nick, req in (("A", RA3), ("B", bad)):
                matcher.join(nick)
                matcher.message(nick, req, 0)
                matcher.message(nick, r"\WIDEN", 0)
            self.assertFalse(matcher.matches(5))


class PeerChatTests(IsolatedAsyncioTestCase):
    async def test_encrypted_session_and_shutdown(self):
        connected: asyncio.Future[Connection] = (
            asyncio.get_running_loop().create_future()
        )

        def client(reader, writer):
            connected.set_result(Connection(reader, writer))

        server = await asyncio.start_server(client, "127.0.0.1", 0)
        self.addAsyncCleanup(server.wait_closed)
        self.addCleanup(server.close)
        async with asyncio.timeout(8):
            port = server.sockets[0].getsockname()[1]
            cfg = Config(
                peerchat=f"127.0.0.1:{port}",
                game="ccgenerals",
                nick="Bot",
                groupid=1,
                profileid=2,
                secret_key="sample",
                cdkey="DEMO-CDKEY",
            )
            ready = asyncio.Event()
            task = asyncio.create_task(run(cfg, ready))
            peer = await connected
            self.addCleanup(peer.writer.close)
            self.addCleanup(task.cancel)
            self.assertEqual((await peer.receive()).params, ["des", "1", "ccgenerals"])
            cipher = ChatCrypt("sample", "outbound", "inbound")
            peer.cipher = cipher
            peer.writer.write(
                b":s 705 * outbound inbound\r\n" + cipher.encrypt(b"PING :check\r\n")
            )
            self.assertEqual((await peer.receive()).command, "USRIP")
            self.assertEqual((await peer.receive()).command, "PONG")
            await peer.send(":s 302 :@192.0.2.1")
            self.assertEqual(
                (await peer.receive()).params[0], peer_user("192.0.2.1", 2)
            )
            self.assertEqual((await peer.receive()).params, ["Bot"])
            await peer.send(":s 001 Bot :welcome")
            self.assertEqual((await peer.receive()).command, "CDKEY")
            await peer.send(":s 706 * 1 :accepted")
            self.assertEqual((await peer.receive()).params, ["#GPG!1"])
            await peer.send(":Bot!u@host JOIN #GPG!1")
            await peer.send(":s 353 Bot = #GPG!1 :@Alice +Bob Bot")
            await peer.send(":s 366 Bot #GPG!1 :done")
            await ready.wait()
            peer.writer.write(cipher.encrypt(b":Broken PRIVMSG Bot :\x00\r\n"))
            await peer.send(r":Outsider PRIVMSG Bot :\WIDEN")
            await peer.send(f":Alice PRIVMSG Bot :{CINFO}")
            self.assertEqual((await peer.receive()).params, ["Alice", "MBOT:WORKING 1"])
            part = f":Bob PRIVMSG Bot :{CINFO}\r\n".encode()
            peer.writer.write(cipher.encrypt(part[:25]))
            await asyncio.sleep(1.05)
            peer.writer.write(cipher.encrypt(part[25:]))
            self.assertEqual((await peer.receive()).params, ["Bob", "MBOT:WORKING 2"])
            first, second = await peer.receive(), await peer.receive()
            self.assertEqual(first.params[1], second.params[1])
            self.assertTrue(first.params[1].startswith("MBOT:MATCHED "))
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual((await peer.receive()).command, "QUIT")
            self.assertFalse(ready.is_set())
