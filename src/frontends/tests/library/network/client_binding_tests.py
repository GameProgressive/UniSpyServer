"""Exercise live socket ownership independently of backend availability."""

import socket
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from core.configs import CONFIG, ServerConfig
from core.contracts.electronic_arts.frames import encode
from core.settings import runtime_options
from frontends.electronic_arts.protocols.fesl.applications.client import Client
from frontends.electronic_arts.protocols.fesl.applications.server_launcher import (
    Service,
)
from frontends.library.transport import gateway
from frontends.library.transport.peers import Peers


class BindingTests(TestCase):
    def test_tcp_reuses_one_client_and_releases_it_on_eof(self):
        config = ServerConfig(
            protocol="ea",
            server_id=uuid4(),
            server_name="FESL",
            listening_address="127.0.0.1",
            listening_port=0,
        )
        with (
            patch.dict(runtime_options, UNISPY_FESL_TLS="off"),
            patch.dict(CONFIG.servers, FESL=config),
        ):
            service = Service()
        calls = []

        def send(path, body):
            info = body["info"]
            peer = Client.pool[f"{info['client_ip']}:{info['client_port']}"]
            calls.append((peer, path, body["data"]["connection_id"]))
            return {"operation": body["data"]["command"]["operation"]}

        frame = encode("fsys", 3, {"TXN": "Hello"})
        with patch.object(gateway, "send", side_effect=send):
            service.start()
            try:
                for _ in range(2):
                    with socket.create_connection(
                        ("127.0.0.1", service.config.listening_port), timeout=3
                    ) as sock:
                        sock.sendall(frame[:5])
                        sock.sendall(frame[5:] + frame)
                        sock.shutdown(socket.SHUT_WR)
                        self.assertEqual(sock.recv(1), b"")
            finally:
                service.stop()
        self.assertEqual(
            [path.rsplit("/", 1)[1] for _, path, _ in calls],
            ["ConnectHandler", "HelloHandler", "HelloHandler", "DisconnectHandler"] * 2,
        )
        for group in (calls[:4], calls[4:]):
            self.assertIsInstance(group[0][0], Client)
            self.assertEqual(len({id(client) for client, _, _ in group}), 1)
            self.assertEqual(len({key for _, _, key in group}), 1)
            self.assertNotIn(group[0][0], Client.pool.values())
        self.assertIsNot(calls[0][0], calls[-1][0])
        self.assertNotEqual(calls[0][2], calls[-1][2])

    def test_medius_disconnect_notified_once_and_keys_released(self):
        from frontends.sony_computer_entertainment.protocols.medius_authentication_server.applications.server_launcher import (
            Service as MAS,
        )

        config = ServerConfig(
            protocol="sce",
            server_id=uuid4(),
            server_name="MAS",
            listening_address="127.0.0.1",
            listening_port=0,
        )
        peers = Peers()
        other = Peers()
        other.codecs[("mas", "unrelated")] = object()
        with patch.dict(CONFIG.servers, MAS=config):
            service = MAS(routing=peers)
        calls = []

        def send(path, body):
            action = body["data"]["command"]["operation"]
            calls.append(action)
            return {"operation": action}

        with patch.object(gateway, "send", side_effect=send):
            service.start()
            try:
                with socket.create_connection(
                    ("127.0.0.1", service.config.listening_port), timeout=3
                ) as sock:
                    sock.sendall(b"\x01\x00\x00")
                    self.assertEqual(sock.recv(1), b"")
            finally:
                service.stop()
        self.assertEqual(calls, ["Connect", "Disconnect"])
        self.assertFalse(peers.codecs)
        self.assertIn(("mas", "unrelated"), other.codecs)

    def test_heartbeat_is_built_locally_only_after_renewal(self):
        from core.contracts.electronic_arts.frames import decode
        from core.contracts.gateway import Request
        from frontends.tests.support.replay import dispatch

        for name, kind in (("FESL", "fsys"), ("Theater", "PING")):
            tick = Request(method="TICK", path="/client", connection_id="sample")

            def renew(path, fields):
                self.assertTrue(path.endswith("/KeepAliveHandler"))
                return {"operation": "KeepAlive"}

            response = dispatch(name, tick, renew)
            self.assertEqual(decode(response.body).kind, kind)
            closed = dispatch(
                name, tick, lambda *args: {"operation": "KeepAlive", "close": True}
            )
            self.assertTrue(closed.close)
            self.assertFalse(closed.body)
