"""Exercise NATNEG and PeerChat handlers against a real loopback URS control API."""

import secrets
import socket
from contextlib import closing
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy.orm import Session

from backends.library.abstractions import handler_base
from backends.library.database.pg_orm import RelayServerCaches, get_engine
from backends.protocols.gamespy.chat import handlers as chat
from backends.protocols.gamespy.chat import requests as chat_api
from backends.protocols.gamespy.nat_negotiation import handlers as nat
from backends.protocols.gamespy.nat_negotiation import requests as nat_api
from core.configs import CONFIG
from core.contracts.base import ClientInfo
from core.contracts.chat.exceptions import NoSuchChannelException
from core.contracts.nat_negotiation.base import MAGIC_DATA
from core.contracts.nat_negotiation.enums import (
    CommandName,
    ConnectPacketStatus,
    NatPortMappingScheme,
    NatPortType,
    NatType,
)
from core.contracts.nat_negotiation.requests import ReportRequest
from core.settings import runtime_options
from frontends.gamespy.protocols.chat.contracts import requests as irc
from frontends.gamespy.protocols.chat.contracts.responses import RelayResponse
from frontends.gamespy.protocols.nat_negotiation.contracts import requests as packets
from frontends.gamespy.protocols.nat_negotiation.contracts.responses import (
    ConnectResponse,
)
from frontends.gamespy.protocols.nat_negotiation.session_relay.applications.server_launcher import (
    Service,
)


@skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class AllocationTests(TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.enterContext(
            patch.object(handler_base, "get_engine", return_value=self.db.connection())
        )
        self.enterContext(
            patch.object(
                handler_base,
                "Session",
                side_effect=lambda connection: Session(
                    connection, join_transaction_mode="create_savepoint"
                ),
            )
        )
        # INITs are submitted synchronously before CONNECT, so there is no
        # transport race to wait for in this harness.
        self.enterContext(patch.object(nat, "sleep"))
        token = secrets.token_hex(24)
        self.enterContext(
            patch.dict(
                runtime_options,
                UNISPY_URS_API_TOKEN=token,
                UNISPY_URS_BIND_IP="127.0.0.1",
                UNISPY_URS_ADVERTISE_IP="127.0.0.1",
                UNISPY_URS_MAX_SESSIONS="4",
            )
        )
        from fastapi.testclient import TestClient

        from backends.routers.home import app
        from frontends.gamespy.protocols.nat_negotiation import leases

        self.enterContext(
            patch.object(leases, "control_client", return_value=TestClient(app))
        )
        with patch.object(CONFIG.servers["URS"], "listening_port", 0):
            service = Service()
        self.addCleanup(service.stop)
        service.start()
        url = f"http://127.0.0.1:{service.config.listening_port}"
        runtime_options["UNISPY_URS_API_URL"] = url
        self.http = self.enterContext(
            httpx.Client(
                base_url=url,
                headers={"Authorization": "Bearer " + token},
                trust_env=False,
            )
        )
        self.server = uuid4()
        self.cookie = bytes.fromhex("f1234567")

    def sessions(self):
        response = self.http.get("/v1/node")
        response.raise_for_status()
        return response.json()["active_sessions"]

    def endpoint(self):
        sock = self.enterContext(
            closing(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        )
        sock.bind(("127.0.0.1", 0))
        sock.settimeout(2)
        return sock

    def init_pair(self, *, direct: bool = False):
        # The first peer uses a game socket (GP). The second has only NN3.
        # Varying the observed negotiation port forces a relay strategy.
        self.peers = [self.endpoint(), self.endpoint()]
        self.connects = []
        for index, peer in enumerate(self.peers):
            game_port = index == 0
            for kind in NatPortType:
                if kind == NatPortType.GP and not game_port:
                    continue
                active = kind == (NatPortType.GP if game_port else NatPortType.NN3)
                sock = peer if active or direct else self.endpoint()
                host, port = sock.getsockname()
                if direct:
                    # Two distinct observed IPs and stable mappings are direct-capable.
                    host = f"192.0.2.{index + 1}"
                info = ClientInfo(
                    server_id=self.server, client_ip=host, client_port=port
                )
                header = (
                    MAGIC_DATA
                    + b"\x03\0"
                    + self.cookie
                    + bytes((kind.value, index, int(game_port)))
                )
                init = packets.InitRequest.gs_parse(
                    header + socket.inet_aton("10.0.0.8") + b"\x12\x34gmtest\0"
                )
                nat.InitHandler(nat_api.InitRequest(info=info, data=init)).handle()
                if active:
                    connect = packets.ConnectRequest.gs_parse(
                        header[:7] + b"\x05" + header[8:]
                    )
                    self.connects.append(
                        nat_api.ConnectRequest(info=info, data=connect)
                    )

    def connect(self, index: int, direct_only: bool = False):
        handler = nat.ConnectHandler(self.connects[index], direct_only=direct_only)
        handler.handle()
        return handler.response.result

    def test_natneg_reuses_both_observed_endpoints(self):
        self.init_pair()
        first = self.connect(0)
        self.assertEqual(first.status, ConnectPacketStatus.NO_ERROR)
        self.assertEqual(first, self.connect(1))
        self.assertEqual(self.sessions(), 1)
        self.assertEqual(first.ip, "127.0.0.1")
        assert first.port is not None
        wire = ConnectResponse(first)
        wire.build()
        self.assertEqual(
            wire.sending_buffer,
            MAGIC_DATA
            + b"\x03\x05"
            + self.cookie
            + socket.inet_aton("127.0.0.1")
            + first.port.to_bytes(2, "big")
            + b"\x01\0",
        )
        # Complete both SDK admissions through the allocated UDP socket.
        relay = ("127.0.0.1", first.port)
        ping = MAGIC_DATA + b"\x03\x07" + self.cookie + bytes(8)
        left, right = self.peers
        left.sendto(ping, relay)
        right.sendto(ping, relay)
        self.assertEqual(left.recvfrom(32), (ping, relay))
        left.sendto(b"game", relay)
        self.assertEqual(right.recvfrom(32), (b"game", relay))

    def test_one_failed_report_moves_both_peers_to_the_same_relay(self):
        self.init_pair(direct=True)
        self.assertEqual(self.connect(0).ip, "192.0.2.2")
        self.assertEqual(self.connect(1).ip, "192.0.2.1")
        self.assertEqual(self.sessions(), 0)

        first = self.connects[0]
        report = ReportRequest(
            **first.data.model_dump(exclude={"command_name"}),
            command_name=CommandName.REPORT,
            game_name="gmtest",
            is_nat_success=False,
            nat_type=NatType.FULL_CONE,
            mapping_scheme=NatPortMappingScheme.CONSISTENT_PORT,
        )
        nat.ReportHandler(nat_api.ReportRequest(info=first.info, data=report)).handle()
        # The peer with no failure of its own asks first.
        relay = self.connect(1)
        self.assertEqual(relay.status, ConnectPacketStatus.NO_ERROR)
        self.assertEqual(relay.ip, "127.0.0.1")
        self.assertEqual(relay, self.connect(0))
        self.assertEqual(self.sessions(), 1)
        self.assertEqual(self.connect(0, direct_only=True).ip, "192.0.2.2")

    def test_direct_mode_and_control_failure_do_not_advertise_a_relay(self):
        self.init_pair()
        self.install_gtr()
        self.assertEqual(
            self.connect(0, direct_only=True).status,
            ConnectPacketStatus.INIT_PACKET_TIMEOUT,
        )
        self.assertEqual(self.sessions(), 0)
        runtime_options["UNISPY_URS_API_TOKEN"] = secrets.token_hex(24)
        failure = self.connect(0)
        self.assertEqual(
            (failure.ip, failure.port, failure.status),
            ("0.0.0.0", 0, ConnectPacketStatus.INIT_PACKET_TIMEOUT),
        )
        self.assertEqual(self.sessions(), 0)

    def install_gtr(self):
        self.db.add(
            RelayServerCaches(
                server_id=self.server,
                public_ip="192.0.2.44",
                public_port=21600,
                client_count=0,
            )
        )
        self.db.flush()

    def test_natneg_delegates_observed_pair_to_listener_without_urs(self):
        runtime_options.pop("UNISPY_URS_API_URL")
        self.init_pair()
        self.install_gtr()
        result = self.connect(0)
        self.assertEqual(result.status, ConnectPacketStatus.NO_ERROR)
        self.assertEqual(
            result.relay_peers, tuple(peer.getsockname() for peer in self.peers)
        )
        self.assertEqual(
            self.connect(1).relay_peers,
            tuple(peer.getsockname() for peer in reversed(self.peers)),
        )
        self.assertEqual(self.sessions(), 0)

    def register(self, nick: str, port: int):
        info = ClientInfo(
            server_id=self.server, client_ip="127.0.0.1", client_port=port
        )
        user = irc.UserRequest.gs_parse(f"USER user{nick} 127.0.0.1 peerchat :Test")
        chat.UserHandler(chat_api.UserRequest(info=info, data=user)).handle()
        chat.NickHandler(
            chat_api.NickRequest(
                info=info, data=irc.NickRequest.gs_parse(f"NICK {nick}")
            )
        ).handle()
        return info

    @staticmethod
    def lookup(info: ClientInfo):
        handler = chat.GetUdpRelayHandler(
            chat_api.GetUdpRelayRequest(
                info=info, data=irc.GetUdpRelayRequest.gs_parse("GETUDPRELAY #urs-room")
            )
        )
        handler.handle()
        return handler.response.result

    def test_peerchat_checks_membership_and_reuses_room(self):
        a, b = self.register("Alice", 24001), self.register("Bob", 24002)
        with self.assertRaises(NoSuchChannelException):
            self.lookup(a)
        self.assertEqual(self.sessions(), 0)
        for peer in (a, b):
            chat.JoinHandler(
                chat_api.JoinRequest(
                    info=peer, data=irc.JoinRequest.gs_parse("JOIN #urs-room")
                )
            ).handle()
        first = self.lookup(a)
        second = self.lookup(b)
        self.assertEqual(first.allocation, second.allocation)
        self.assertEqual(self.sessions(), 1)
        response = RelayResponse(first)
        response.build()
        self.assertRegex(
            response.sending_buffer,
            r"^:unispy\.net 712 Alice #urs-room [1-9]\d* 127\.0\.0\.1 [1-9]\d*\r\n$",
        )
        self.install_gtr()
        runtime_options["UNISPY_URS_API_TOKEN"] = secrets.token_hex(24)
        denied = RelayResponse(self.lookup(b))
        denied.build()
        self.assertEqual(
            denied.sending_buffer,
            ":unispy.net 404 Bob #urs-room :Cannot send to channel\r\n",
        )
