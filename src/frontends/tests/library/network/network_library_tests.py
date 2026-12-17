"""A protocol outside GameSpy must work without registering a name or a framer."""

import json
import logging
import socket
import socketserver
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import Mock, patch
from urllib.parse import urlsplit
from uuid import uuid4

from websockets.sync.server import serve

from core.configs import CONFIG, ServerConfig
from core.contracts.base import RequestBase, ResultBase
from core.contracts.http_data import HttpData
from core.log_manager import LogWriter
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.connections import ServerParams, WorkerMixin
from frontends.library.abstractions.contracts import ResponseBase
from frontends.library.abstractions.handler import CmdHandlerBase
from frontends.library.abstractions.server_launcher import ServiceBase
from frontends.library.network.backend_client import backend
from frontends.library.network.http_handler import HttpClient, HttpService
from frontends.library.network.tcp_handler import TcpConnection, TcpService
from frontends.library.network.udp_handler import UdpService
from frontends.library.network.websocket import WebSocketListener


class Echo(ClientBase):
    def on_received(self, buffer: bytes) -> None:
        self.connection.send(buffer)


class HttpEcho(HttpClient):
    def on_received(self, buffer: bytes) -> None:
        self.connection.send(
            HttpData(
                path=None, headers={"Content-Length": len(buffer)}, body=buffer.decode()
            )
        )


class ProbeResult(ResultBase):
    data: str


class ProbeResponse(ResponseBase):
    _result: ProbeResult

    def build(self) -> None:
        self.sending_buffer = self._result.data


class Probe(CmdHandlerBase):
    _result: ProbeResult
    _response: ProbeResponse


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.config = ServerConfig(
            protocol="example",
            server_name="Echo",
            server_id=uuid4(),
            listening_address="127.0.0.1",
            listening_port=0,
        )
        self.logger = LogWriter(logging.getLogger("network-tests"))
        self.enterContext(
            patch("core.log_manager.LogManager.create", return_value=self.logger)
        )
        self.enterContext(patch.object(CONFIG.unittest, "is_collect_request", False))

    def launch(self, transport, client: type[ClientBase] = Echo):
        launcher = ServiceBase(self.config, client, transport)
        self.addCleanup(launcher.stop)
        launcher.start()
        self.assertEqual(self.config.listening_port, 0)
        self.assertGreater(launcher.config.listening_port, 0)
        return launcher

    def test_tcp_unframed_binary(self):
        launcher = self.launch(TcpService)
        address = (self.config.listening_address, launcher.config.listening_port)
        with socket.create_connection(address, timeout=2) as peer:
            with peer.makefile("rb") as stream:
                for chunk in (b"\x00\xffabc", b"\x00" * 8193):
                    peer.sendall(chunk)
                    self.assertEqual(stream.read(len(chunk)), chunk)

    def test_udp_keeps_datagram_boundary(self):
        launcher = self.launch(UdpService)
        address = (self.config.listening_address, launcher.config.listening_port)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as peer:
            peer.settimeout(2)
            for value in (b"\x00\xff", b"second\npacket"):
                peer.sendto(value, address)
                self.assertEqual(peer.recvfrom(128), (value, address))

    def test_http_method_and_body(self):
        launcher = self.launch(HttpService, HttpEcho)
        conn = HTTPConnection(
            self.config.listening_address, launcher.config.listening_port, timeout=2
        )
        self.addCleanup(conn.close)
        conn.request("POST", "/echo", b"payload")
        self.assertEqual(conn.getresponse().read(), b"payload")
        conn.request("GET", "/echo")
        self.assertEqual(conn.getresponse().status, 405)

    def test_raw_handler_can_take_socket_ownership(self):
        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                self.request.sendall(b"greeting")

        class RawTransport(TcpService):
            handler_cls = Handler

        port = self.launch(RawTransport, ClientBase).config.listening_port
        with socket.create_connection(("127.0.0.1", port), timeout=2) as peer:
            with peer.makefile("rb") as stream:
                self.assertEqual(stream.read(), b"greeting")

    def test_ipv6_loopback(self):
        if not socket.has_ipv6:
            self.skipTest("IPv6 unavailable")
        self.config.listening_address = "::1"
        try:
            launcher = self.launch(TcpService)
        except OSError as exc:
            import errno

            if exc.errno not in (errno.EAFNOSUPPORT, errno.EADDRNOTAVAIL):
                raise
            self.skipTest("IPv6 loopback unavailable")
        with socket.create_connection(
            ("::1", launcher.config.listening_port), timeout=2
        ) as peer:
            peer.sendall(b"v")
            self.assertEqual(peer.recv(1), b"v")

    def test_worker_limit_and_graceful_drain(self):
        params = ServerParams(
            self.config, Echo, self.logger, max_workers=1, drain_grace_secs=2
        )
        transport = TcpService(params)
        self.addCleanup(transport.stop)
        transport.start()
        server = transport._server
        assert isinstance(server, socketserver.TCPServer)
        assert isinstance(server, WorkerMixin)
        address = ("127.0.0.1", server.socket.getsockname()[1])
        with socket.create_connection(address, timeout=2) as active:
            active.sendall(b"a")
            self.assertEqual(active.recv(1), b"a")
            with socket.create_connection(address, timeout=2) as extra:
                self.assertEqual(extra.recv(1), b"")
            draining = threading.Event()
            original = server.disconnect_all

            def drain():
                draining.set()
                original()

            with patch.object(server, "disconnect_all", side_effect=drain):
                closer = threading.Thread(target=transport.stop)
                closer.start()
                try:
                    self.assertTrue(draining.wait(2))
                    active.sendall(b"b")
                    self.assertEqual(active.recv(1), b"b")
                finally:
                    active.close()
                    closer.join(timeout=4)
                self.assertFalse(closer.is_alive())

    def test_drain_timeout_cancels_upstream_before_join(self):
        blocked = threading.Event()
        released = threading.Event()
        cancel = Mock(side_effect=released.set)

        class Waiting(ClientBase):
            def on_received(self, buffer: bytes) -> None:
                blocked.set()
                released.wait(3)

        transport = TcpService(
            ServerParams(
                self.config,
                Waiting,
                self.logger,
                drain_grace_secs=0.02,
                on_drain_timeout=cancel,
            )
        )
        self.addCleanup(transport.stop)
        transport.start()
        server = transport._server
        assert isinstance(server, socketserver.TCPServer)
        address = ("127.0.0.1", server.socket.getsockname()[1])
        with socket.create_connection(address, timeout=2) as peer:
            peer.sendall(b"x")
            self.assertTrue(blocked.wait(2))
            transport.stop()
            self.assertEqual(peer.recv(1), b"")
        transport.stop()
        cancel.assert_called_once_with()

    def test_invalid_transport_limits(self):
        with self.assertRaises(ValueError):
            ServerParams(self.config, Echo, self.logger, max_workers=0)
        with self.assertRaises(ValueError):
            ServerParams(self.config, Echo, self.logger, drain_grace_secs=float("inf"))

    def test_protocol_route_and_typed_result(self):
        conn = TcpConnection(
            Mock(client_address=("127.0.0.1", 12345)),
            ServerParams(self.config, Echo, self.logger),
        )
        req = RequestBase(raw_request="value", command_name="probe")
        with patch.object(
            backend, "post_json", return_value=(200, {"result": {"data": "reply"}})
        ) as post:
            Probe(conn._client, req).handle()
        self.assertEqual(urlsplit(post.call_args.args[0]).path, "/example/Echo/Probe")
        packet = post.call_args.kwargs["json"]
        self.assertEqual(packet["info"]["server_id"], str(self.config.server_id))
        self.assertEqual(packet["data"]["raw_request"], "")
        conn.handler.request.sendall.assert_called_once_with(b"reply")

    def test_configured_id_is_used_for_every_route(self):
        template_id = self.config.server_id
        first, second = self.launch(TcpService), self.launch(TcpService)
        self.assertEqual(self.config.server_id, template_id)
        self.assertNotEqual(first._instance, second._instance)
        with patch(
            "frontends.library.abstractions.server_launcher.WebSocketListener"
        ) as broker:
            for service in (first, second):
                service._start_websocket()
                route = str(template_id)
                self.assertEqual(service._registration()["info"]["server_id"], route)
                self.assertEqual(
                    service._registration()["data"]["config"]["server_id"], route
                )
                self.assertEqual(
                    service._network_server.unispy_param.config.server_id,
                    service.config.server_id,
                )
                self.assertEqual(
                    urlsplit(broker.call_args.kwargs["url"]).query, "server_id=" + route
                )

    def test_duplicate_registration_stops_startup(self):
        from frontends.library.abstractions.server_launcher import ServicesFactory

        service = ServiceBase(self.config, Echo, TcpService)
        with (
            patch.object(
                backend,
                "post_json",
                return_value=(409, {"detail": "duplicate server ID"}),
            ),
            patch.object(backend, "post") as unregister,
            patch.object(service, "start") as start,
            patch("builtins.print"),
            self.assertRaisesRegex(RuntimeError, "409"),
        ):
            ServicesFactory([service]).start()
        start.assert_not_called()
        unregister.assert_not_called()
        self.assertFalse(service._scheduler.jobs)

    def test_lifecycle_keeps_instance_after_rejected_heartbeat(self):
        with (
            patch.object(
                backend, "post_json", side_effect=[(200, {}), (409, {}), (200, {})]
            ) as post,
            patch.object(backend, "post") as stop,
        ):
            service = self.launch(UdpService)
            self.assertEqual(service._websocket_path(), "/example/Echo/ws")
            service.start_post_tasks()
            service._run_heartbeat()
            service._run_heartbeat()
            service.stop()
        calls = [urlsplit(c.args[0]) for c in post.call_args_list]
        self.assertEqual(
            [c.path for c in calls],
            ["/services/register", "/services/heartbeat", "/services/heartbeat"],
        )
        for call in post.call_args_list:
            envelope = json.loads(call.kwargs["data"])
            self.assertEqual(envelope["data"]["instance"], str(service._instance))
            data = envelope["data"]["config"]
            self.assertEqual(data["protocol"], "example")
            self.assertEqual(data["listening_port"], service.config.listening_port)
        stop.assert_called_once()
        unregister = urlsplit(stop.call_args.args[0])
        self.assertEqual(unregister.path, "/services/unregister")
        self.assertEqual({c.query for c in calls}, {unregister.query})
        self.assertFalse(service._scheduler.jobs)

    def test_websocket_delivery_and_stop(self):
        connected, received = threading.Event(), threading.Event()

        def echo(ws):
            ws.send("ready")
            ws.send("event")
            for _ in ws:
                break

        def handle(message):
            if message == "ready":
                connected.set()
            if message == "event":
                received.set()

        with serve(echo, "127.0.0.1", 0) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                port = server.socket.getsockname()[1]
                listener = WebSocketListener(
                    "echo", f"ws://127.0.0.1:{port}/", self.logger, handle
                )
                listener.subscribe()
                try:
                    self.assertTrue(connected.wait(3))
                    with self.assertRaises(RuntimeError):
                        listener.publish_message("business request")
                    self.assertTrue(received.wait(3))
                finally:
                    listener.unsubscribe()
                self.assertFalse(listener._thread.is_alive())
            finally:
                server.shutdown()
                thread.join(timeout=3)

    def test_legacy_imports_share_transports(self):
        from frontends.gamespy.library.network import (
            backend_client,
            http_handler,
            tcp_handler,
            udp_handler,
            websocket_brocker,
        )

        self.assertIs(backend_client.backend, backend)
        self.assertIs(http_handler.HttpService, HttpService)
        self.assertIs(udp_handler.UdpService, UdpService)
        self.assertIs(websocket_brocker.WebSocketListener, WebSocketListener)
        self.assertTrue(issubclass(tcp_handler.TcpService, TcpService))
