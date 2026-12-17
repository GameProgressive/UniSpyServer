import unittest
from datetime import datetime
from unittest.mock import Mock, patch
from uuid import uuid4

from sqlalchemy.orm import Session

from backends.protocols.gamespy.server_browser import geolocation
from backends.protocols.gamespy.server_browser.v2 import data, handlers, requests
from core.configs import CONFIG
from core.contracts.query_report.enums import GameServerStatus
from core.contracts.query_report.game_server_info import GameServerInfo
from core.settings import runtime_options
from frontends.gamespy.protocols.server_browser.v2.aggregates.encryption import EnctypeX
from frontends.gamespy.protocols.server_browser.v2.contracts.responses import (
    PushDeleteResponse,
    PushKeysResponse,
    PushServerResponse,
)
from frontends.gamespy.protocols.server_browser.v2.contracts.results import (
    PushKeysResult,
    ServerInfoResult,
)
from frontends.tests.gamespy.server_browser.mock_objects import create_v2_client


def request(flags: int) -> bytes:
    body = (
        b"\x00\x01\x03\x00\x00\x00\x00gmtest\0gmtest\0abcdefgh(numplayers > 5 and country = 'US') or hostname like 'demo%'\0\\hostname\0"
        + flags.to_bytes(4, "big")
    )
    return (len(body) + 2).to_bytes(2, "big") + body


class PushTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(CONFIG.unittest, "is_raise_except", True))
        self.client = create_v2_client()
        self.frames = []
        self.enterContext(
            patch.object(self.client.connection, "send", side_effect=self.frames.append)
        )
        self.servers = []
        self.enterContext(patch.object(data, "get_secret_key", return_value="123567"))
        self.enterContext(
            patch.object(
                data,
                "get_server_info_list_with_game_name",
                side_effect=lambda *args: [
                    x.model_copy(deep=True) for x in self.servers
                ],
            )
        )
        self.enterContext(
            patch(
                "frontends.library.abstractions.handler.backend.post_json",
                side_effect=self.post,
            )
        )
        self.info = GameServerInfo(
            server_id=uuid4(),
            host_ip_address="192.0.2.10",
            instant_key="abc",
            game_name="gmtest",
            query_report_port=6501,
            update_time=datetime.now(),
            status=GameServerStatus.NORMAL,
            data={"hostname": "room", "numplayers": "7", "country": "US"},
        )

    def post(self, url, json):
        handler = handlers.ServerMainListHandler(
            requests.ServerListRequest.model_validate(json)
        )
        with Session() as session:
            handler.handle_in_session(session)
        return 200, handler.response.model_dump(mode="json")

    def test_encrypted_subscription(self):
        self.client.on_received(request(4))
        refresh = self.client.refresh
        assert refresh is not None
        self.assertEqual(len(self.frames), 2)
        keys = PushKeysResponse(PushKeysResult())
        keys.build()
        self.assertEqual(keys.sending_buffer[2:5], b"\1\11\0")
        self.assertIn(b"\1numplayers\0", keys.sending_buffer)
        self.servers.append(self.info)
        refresh()
        self.assertEqual(len(self.frames), 3)
        refresh()
        self.assertEqual(len(self.frames), 3)
        self.info.data["hostname"] = "demo"
        refresh()
        self.assertEqual(len(self.frames), 4)
        self.info.data.update(hostname="room", numplayers="3")
        refresh()
        self.assertEqual(len(self.frames), 5)
        self.client.on_received(request(0))
        self.assertIsNone(self.client.refresh)
        refresh()
        self.assertEqual(len(self.frames), 6)
        self.client.on_disconnected()

    def test_framing_and_continuous_cipher(self):
        self.info.data.update(natneg="", unsolicitedudp="")
        result = ServerInfoResult(game_server_info=self.info)
        update = PushServerResponse(result)
        delete = PushDeleteResponse(result)
        update.build()
        delete.build()
        self.assertEqual(delete.sending_buffer, b"\0\t\4\xc0\0\x02\x0a\x19\x65")
        self.assertEqual(update.sending_buffer[2:10], b"\2\x50\xc0\0\x02\x0a\x19\x65")
        self.assertTrue(update.sending_buffer.endswith(b"\0\7\0"))
        first = b"0123456789abcdinitial"
        crypt = EnctypeX("123567", "abcdefgh")
        frames = [first, update.sending_buffer, delete.sending_buffer]
        self.assertEqual(
            b"".join(crypt.encrypt(frame) for frame in frames),
            EnctypeX("123567", "abcdefgh").encrypt(b"".join(frames)),
        )

    def test_geoip(self):
        db = Mock()
        db.get.return_value = {"country": {"iso_code": "GB"}}
        with (
            patch.dict(runtime_options, UNISPY_SERVER_BROWSER_GEOIP_DATABASE="test"),
            patch.object(geolocation, "_reader", return_value=db),
        ):
            self.assertEqual(
                geolocation.locate("192.0.2.1", {"region": "9"}),
                {"country": "UK", "region": "4259840"},
            )


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires isolated PostgreSQL"
)
class ListingTests(unittest.TestCase):
    def test_qr1_qr2_visibility_shutdown_expiry(self):
        from datetime import timedelta

        from backends.library.database.engine import get_engine
        from backends.protocols.gamespy.query_report import data as storage
        from backends.protocols.gamespy.query_report import handlers as qr
        from backends.protocols.gamespy.query_report import requests as packets
        from core.contracts.base import ClientInfo
        from core.contracts.query_report.v2.enums import CommndName
        from core.contracts.query_report.v2.requests import HeartbeatRequest
        from frontends.gamespy.protocols.query_report.v1.contracts.requests import (
            LegacyHeartbeatRequest,
        )

        name = uuid4().hex[:12]
        info = ClientInfo(client_ip="192.0.2.81", client_port=16251, server_id=uuid4())
        legacy = LegacyHeartbeatRequest.gs_parse(
            rf"\gamename\{name}\hostname\A\hostport\7777\final\\queryid\2.1"
        )
        with Session(get_engine()) as session:
            qr.HeartbeatHandlerV1(
                packets.HeartbeatRequestV1(info=info, data=legacy)
            ).handle_in_session(session)
            other = info.model_copy(update={"client_port": 16252})
            modern = HeartbeatRequest(
                command_name=CommndName.HEARTBEAT,
                raw_request=b"",
                instant_key="12",
                game_name=name,
                group_id=None,
                status=GameServerStatus.NORMAL,
                game_data={"hostname": "B"},
            )

            def send():
                qr.HeartbeatHandler(
                    packets.HeartBeatRequest(info=other, data=modern)
                ).handle_in_session(session)

            def names():
                return [
                    item.data["hostname"]
                    for item in data.get_server_info_list_with_game_name(name, session)
                ]

            send()
            self.assertEqual(names(), ["A", "B"])
            modern.status = GameServerStatus.SHUTDOWN
            send()
            self.assertEqual(names(), ["A"])
            row = storage.get_game_server_cache_by_ip_port(
                info.client_ip, info.client_port, session
            )
            assert row is not None
            row.update_time = datetime.now() - timedelta(seconds=181)
            self.assertEqual(names(), [])
