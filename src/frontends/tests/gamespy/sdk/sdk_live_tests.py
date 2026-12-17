"""Offline replay of local SDK traffic. All identities are synthetic."""

import json
import unittest
from pathlib import Path

from frontends.gamespy.protocols.chat.contracts import requests as chat
from frontends.gamespy.protocols.chat.contracts import responses as irc
from frontends.gamespy.protocols.chat.contracts import results as cr
from frontends.gamespy.protocols.game_status.contracts.requests import AuthGameRequest
from frontends.gamespy.protocols.game_status.contracts.responses import AuthGameResponse
from frontends.gamespy.protocols.game_status.contracts.results import AuthGameResult
from frontends.gamespy.protocols.presence_connection_manager.contracts import (
    requests as pcm,
)
from frontends.gamespy.protocols.presence_connection_manager.contracts import (
    responses as gp,
)
from frontends.gamespy.protocols.presence_connection_manager.contracts import (
    results as gr,
)
from frontends.gamespy.protocols.presence_search_player.contracts import requests as psp
from frontends.gamespy.protocols.presence_search_player.contracts import (
    responses as search,
)
from frontends.gamespy.protocols.presence_search_player.contracts import results as sr
from frontends.gamespy.protocols.query_report.v2.contracts.requests import (
    HeartbeatRequest,
)
from frontends.gamespy.protocols.query_report.v2.contracts.responses import (
    HeartbeatResponse,
)
from frontends.gamespy.protocols.query_report.v2.contracts.results import (
    HeartbeatResult,
)
from frontends.gamespy.protocols.server_browser.v2.contracts.requests import (
    ServerListRequest,
)
from frontends.gamespy.protocols.server_browser.v2.contracts.responses import (
    ServerMainListResponse,
)
from frontends.gamespy.protocols.server_browser.v2.contracts.results import (
    ServerMainListResult,
)

PACKETS = json.loads(Path(__file__).with_name("sdk_packets.json").read_text())


class SDKLiveReplayTests(unittest.TestCase):
    def check_packet(self, key, response):
        response.build()
        expected = PACKETS[key]["response"]
        if key in ("QR", "SBv2"):
            expected = bytes.fromhex(expected)
        self.assertEqual(response.sending_buffer, expected)

    def test_chat_registration(self):
        packet = PACKETS["Chat"]
        user, nick = packet["request"].splitlines()
        self.assertEqual(chat.UserRequest.gs_parse(user).user_name, "sdk")
        req = chat.NickRequest.gs_parse(nick)
        self.check_packet(
            "Chat", irc.NickResponse(cr.NickResult(nick_name=req.nick_name))
        )

    def test_chat_ping(self):
        packet = PACKETS["Ping"]
        chat.PingRequest.gs_parse(packet["request"])
        self.check_packet("Ping", irc.PingResponse(cr.PingResult(**packet["result"])))

    def test_stats_auth(self):
        packet = PACKETS["GS"]
        req = AuthGameRequest.gs_parse(packet["request"])
        self.assertEqual((req.game_name, req.port, req.local_id), ("gmtest", 25000, 1))
        self.check_packet("GS", AuthGameResponse(AuthGameResult(**packet["result"])))

    def test_missing_email(self):
        packet = PACKETS["PSP"]
        req = psp.ValidRequest.gs_parse(packet["request"])
        self.assertEqual(req.email, "sdk@example.com")
        self.check_packet(
            "PSP", search.ValidResponse(sr.ValidResult(**packet["result"]))
        )

    def test_registration(self):
        packet = PACKETS["NewUser"]
        req = psp.NewUserRequest.gs_parse(packet["request"])
        self.assertEqual(req.nick, "sdkuser")
        self.check_packet(
            "NewUser", search.NewUserResponse(sr.NewUserResult(**packet["result"]))
        )

    def test_login_and_lists(self):
        packet = PACKETS["Login"]
        req = pcm.LoginRequest.gs_parse(packet["request"])
        result = dict(packet["result"])
        self.assertEqual(req.user_challenge, result["user_challenge"])
        registration = psp.NewUserRequest.gs_parse(PACKETS["NewUser"]["request"])
        result["data"] = dict(result["data"], password_hash=registration.password)
        self.check_packet("Login", gp.LoginResponse(gr.LoginResult(**result)))
        self.check_packet(
            "Buddy",
            gp.BuddyListResponse(gr.BuddyListResult(**PACKETS["Buddy"]["result"])),
        )
        self.check_packet(
            "Block",
            gp.BlockListResponse(gr.BlockListResult(**PACKETS["Block"]["result"])),
        )

    def test_heartbeat(self):
        req = HeartbeatRequest.gs_parse(bytes.fromhex(PACKETS["QR"]["request"]))
        self.assertEqual(req.game_name, "gmtest")
        self.assertEqual(req.game_data["hostname"], "GameSpy QR2 Sample")
        self.check_packet(
            "QR",
            HeartbeatResponse(
                HeartbeatResult(
                    command_name=req.command_name,
                    instant_key=req.instant_key,
                    remote_ip="127.0.0.1",
                    remote_port=11111,
                )
            ),
        )

    def test_browser(self):
        packet = PACKETS["SBv2"]
        req = ServerListRequest.gs_parse(bytes.fromhex(packet["request"]))
        result = ServerMainListResult(**packet["result"])
        self.assertEqual(req.keys, result.keys)
        self.assertEqual(req.game_name, result.servers_info[0].game_name)
        self.check_packet("SBv2", ServerMainListResponse(result))

    def test_peer_connect(self):
        self.assertEqual(
            chat.CryptRequest.gs_parse(PACKETS["Crypt"]["request"]).gamename, "gmtest"
        )
        self.check_packet(
            "Crypt", irc.CryptResponse(cr.CryptResult(secret_key="secret"))
        )
        chat.UserIPRequest.gs_parse(PACKETS["UserIP"]["request"])
        self.check_packet(
            "UserIP", irc.UserIPResponse(cr.UserIPResult(remote_ip="127.0.0.1"))
        )
        user, nick = PACKETS["Peer"]["request"].splitlines()
        chat.UserRequest.gs_parse(user)
        req = chat.NickRequest.gs_parse(nick)
        self.check_packet(
            "Peer", irc.NickResponse(cr.NickResult(nick_name=req.nick_name))
        )

    def test_sake_empty_records(self):
        from frontends.gamespy.library.network.http_data import HttpData
        from frontends.gamespy.protocols.web_services.modules.sake.contracts.requests import (
            GetMyRecordsRequest,
        )
        from frontends.gamespy.protocols.web_services.modules.sake.contracts.responses import (
            GetMyRecordsResponse,
        )
        from frontends.gamespy.protocols.web_services.modules.sake.contracts.results import (
            GetMyRecordsResult,
        )

        packet = PACKETS["SAKE"]
        req = GetMyRecordsRequest.gs_parse(HttpData(**packet["request"]))
        result = GetMyRecordsResult(**packet["result"])
        self.assertEqual(req.fields, result.fields)
        response = GetMyRecordsResponse(result)
        response.build()
        self.assertEqual(response.sending_buffer.body, packet["response"])

    def test_nat_connect_and_report(self):
        from frontends.gamespy.protocols.nat_negotiation.contracts.requests import (
            InitRequest,
            ReportRequest,
        )
        from frontends.gamespy.protocols.nat_negotiation.contracts.responses import (
            ConnectResponse,
        )
        from frontends.gamespy.protocols.nat_negotiation.contracts.results import (
            ConnectResult,
        )

        for index in (0, 1):
            with self.subTest(index=index):
                packet = PACKETS[f"NAT{index}"]
                req = InitRequest.gs_parse(bytes.fromhex(packet["request"]))
                result = ConnectResult(**packet["result"])
                self.assertEqual(req.cookie, result.cookie)
                self.assertTrue(result.is_both_client_ready)
                response = ConnectResponse(result)
                response.build()
                self.assertEqual(response.sending_buffer.hex(), packet["response"])
                # Only retain the report up to the NUL-terminated game name.
                report = ReportRequest.gs_parse(bytes.fromhex(packet["report"]))
                self.assertEqual(report.cookie, req.cookie)
                self.assertEqual(report.client_index.value, index)
                self.assertEqual(report.game_name, req.game_name)
                self.assertTrue(report.is_nat_success)
