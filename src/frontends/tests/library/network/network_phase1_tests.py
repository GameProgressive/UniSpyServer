import socket
import socketserver
import threading
import unittest
from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock, patch

import requests

from frontends.gamespy.library.abstractions.connections import (
    NetworkServiceBase,
    WorkerMixin,
)
from frontends.gamespy.library.exceptions.general import UniSpyException
from frontends.gamespy.library.network.backend_client import BackendClient
from frontends.gamespy.library.network.tcp_handler import TcpConnection
from frontends.gamespy.protocols.game_status.aggregates.gscrypt import GSCrypt
from frontends.library.network.framing import FrameBuffer


class NetworkTests(unittest.TestCase):
    def test_gp_partial_tail(self):
        buf = FrameBuffer(b"\\final\\")
        self.assertEqual(
            list(buf.feed(b"\\ka\\\\final\\\\login\\user")), [b"\\ka\\\\final\\"]
        )
        self.assertEqual(list(buf.feed(b"\\fin")), [])
        self.assertEqual(list(buf.feed(b"al\\")), [b"\\login\\user\\final\\"])

    def test_binary_every_split(self):
        frames = [b"\0\4\x01\x00", b"\0\5\x02ab"]
        wire = b"".join(frames)
        for i in range(len(wire) + 1):
            buf = FrameBuffer()
            self.assertEqual(
                list(buf.feed(wire[:i])) + list(buf.feed(wire[i:])), frames
            )

    def test_limits(self):
        for buf, data in [
            (FrameBuffer(), b"\0\0"),
            (FrameBuffer(limit=10), b"\0\x0b"),
            (FrameBuffer(b"\n", limit=4), b"abcd"),
        ]:
            with self.assertRaises(ValueError):
                list(buf.feed(data))

    def connection(self, name):
        conn = TcpConnection.__new__(TcpConnection)
        conn.unispy_param = Mock(config=SimpleNamespace(server_name=name))
        conn._client = Mock(crypto=None)
        conn.on_connected()
        return conn

    def test_chat_switch_in_same_read(self):
        conn = self.connection("Chat")
        received = []

        def dispatch(line):
            received.append(line)
            cast(Mock, conn._client).crypto = SimpleNamespace(
                decrypt=lambda data: bytes(b ^ 1 for b in data)
            )

        cast(Mock, conn._client).dispatch_frame.side_effect = dispatch
        line = "PRIVMSG #room :你好\r\n".encode()
        wire = bytes(b ^ 1 for b in line)
        conn.on_received(b"CRYPT test\r\n" + wire[:-4])
        conn.on_received(wire[-4:])
        self.assertEqual(received, [b"CRYPT test\r\n", line])

    def test_stats_frames_before_decrypt(self):
        conn = self.connection("GameStatus")
        cipher = GSCrypt()
        received = []
        cast(Mock, conn._client).on_received.side_effect = lambda data: received.append(
            cipher.decrypt(data)
        )
        frames = [b"\\auth\\1\\final\\", b"\\newgame\\2\\final\\"]
        wire = b"".join(cipher.encrypt(line) for line in frames)
        conn.on_received(wire[:3])
        conn.on_received(wire[3:])
        self.assertEqual(received, frames)

    @patch("requests.Session")
    def test_backend_timeout_no_retry(self, factory):
        client = BackendClient()
        session = factory.return_value
        session.post.side_effect = requests.ReadTimeout()
        with self.assertRaises(UniSpyException):
            client.post("http://localhost/", json={})
        session.post.assert_called_once_with(
            "http://localhost/", json={}, timeout=(3, 10), allow_redirects=False
        )
        session.close.assert_called_once()

    @patch("requests.Session")
    def test_backend_reuse_and_invalid_response(self, factory):
        client = BackendClient()
        self.addCleanup(client.close)
        response = factory.return_value.post.return_value
        response.status_code = 450
        response.json.return_value = {"message": "test"}
        self.assertEqual(
            client.post_json("http://localhost/"), (450, {"message": "test"})
        )
        response.json.side_effect = ValueError()
        with self.assertRaises(UniSpyException):
            client.post_json("http://localhost/")
        factory.assert_called_once()

    def test_stop_active_reader_and_rebind(self):
        ready = threading.Event()

        class Reader(socketserver.BaseRequestHandler):
            def handle(self):
                ready.set()
                self.request.recv(1)

        class Server(WorkerMixin, socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            idle_timeout = 2

        service = NetworkServiceBase(Mock())
        service._server = Server(("127.0.0.1", 0), Reader)
        address = cast(tuple[str, int], service._server.server_address)
        self.addCleanup(service.stop)
        service.start()
        with socket.create_connection(address, timeout=1) as peer:
            self.assertTrue(ready.wait(1))
            service.stop()
            self.assertEqual(peer.recv(1), b"")
        with Server(address, Reader):
            pass
