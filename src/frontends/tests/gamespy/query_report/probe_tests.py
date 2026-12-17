import unittest
from time import monotonic
from unittest.mock import Mock, patch

from core.settings import runtime_options
from frontends.gamespy.protocols.query_report.applications import probe


class ProbeTests(unittest.TestCase):
    def test_qr1_out_of_order(self):
        sock = Mock()
        sock.recv.side_effect = [
            b"\\echo\\1\\final\\\\queryid\\3.2",
            b"\\hostname\\room\\queryid\\3.1",
        ]
        self.assertTrue(probe._qr1(sock, b"\0\0\0\1", monotonic() + 1))
        sock.send.assert_called_once_with(b"\\status\\\\echo\\1")

    def test_qr1_invalid(self):
        for packet in [
            b"\\echo\\9\\final\\\\queryid\\3.1",
            b"\\echo\\1\\final\\\\queryid\\3.129",
            b"\\echo\\1\\final\\",
        ]:
            sock = Mock()
            sock.recv.return_value = packet
            self.assertFalse(probe._qr1(sock, b"\0\0\0\1", monotonic() + 1))

    def test_qr2_challenge_and_legacy(self):
        sock = Mock()
        sock.recv.side_effect = [b"\x09abcd-1\0", b"\0abcd"]
        self.assertTrue(probe._qr2(sock, b"abcd", monotonic() + 1))
        sock.send.assert_called_with(b"\xfe\xfd\0abcd\xff\xff\xff\xff\0\0\0")
        sock.recv.side_effect = [TimeoutError(), b"\0abcd"]
        self.assertTrue(probe._qr2(sock, b"abcd", monotonic() + 1))
        sock.send.assert_called_with(b"\xfe\xfd\0abcd\0\0\0")
        sock.recv.side_effect = [b"\x09xxxx1\0"]
        self.assertFalse(probe._qr2(sock, b"abcd", monotonic() + 1))

    def test_probe_scope_and_timeout(self):
        with (
            patch.dict(runtime_options, UNISPY_QR_QUERY_PROBE="1"),
            patch.object(probe.socket, "socket") as factory,
        ):
            self.assertTrue(probe.reachable("127.0.0.1", 6500, 1))
            factory.assert_not_called()
            sock = factory.return_value.__enter__.return_value
            sock.recv.side_effect = TimeoutError()
            self.assertFalse(probe.reachable("8.8.8.8", 6500, 2))
            sock.connect.assert_called_once_with(("8.8.8.8", 6500))

    def test_legacy_status_dispatch_and_rejected_probe(self):
        from core.configs import CONFIG

        from .mock_objects import create_client

        self.enterContext(patch.object(CONFIG.unittest, "is_raise_except", True))
        client = create_client()
        send = self.enterContext(patch.object(client.connection, "send"))
        client.on_received(b"\\heartbeat\\6500\\gamename\\gmtest\\statechanged\\1")
        send.assert_called_once_with(b"\\status\\")
        packet = b"\\gamename\\gmtest\\hostname\\Room\\hostport\\27000\\final\\\\queryid\\1.1"
        with (
            patch(
                "frontends.gamespy.protocols.query_report.v1.applications.handlers.reachable",
                side_effect=[False, True],
            ) as check,
            patch(
                "frontends.library.abstractions.handler.backend.post_json",
                return_value=(200, {"message": "ok"}),
            ) as post,
        ):
            client.on_received(packet)
            post.assert_not_called()
            client.on_received(packet)
            post.assert_called_once()
            check.assert_called_with(
                client.connection.remote_ip, client.connection.remote_port, 1
            )
            self.assertTrue(post.call_args.args[0].endswith("/LegacyHeartbeatHandler"))
