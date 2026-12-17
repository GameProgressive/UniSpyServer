import json
import logging
import socket
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from core.configs import CONFIG, RecorderConfig
from core.contracts.http_data import HttpData
from core.listener import LogWriter
from frontends.gamespy.library.network.tcp_handler import TcpService
from frontends.gamespy.protocols.presence_connection_manager.applications.client import (
    Client,
)
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.server_launcher import ServiceBase
from frontends.library.recorder import recorder


class RecorderTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.options = RecorderConfig(enabled=True, directory=str(self.root))
        self.enterContext(patch.object(recorder, "config", self.options))
        self.enterContext(patch.object(recorder, "warned", False))
        self.config = CONFIG.servers["PresenceConnectionManager"].model_copy(
            update={"listening_address": "127.0.0.1", "listening_port": 0}
        )

    def rows(self):
        return [
            json.loads(line)
            for path in self.root.glob("*.jsonl")
            for line in path.read_text().splitlines()
        ]

    def client(self):
        client = object.__new__(ClientBase)
        client.server_config = self.config
        client.connection = Mock()
        client.crypto = None
        return client

    def test_pcm_login(self):
        reply = Mock(status_code=450)
        reply.json.return_value = {
            "exception_name": "GPLoginBadPasswordException",
            "message": "secret-value",
            "exception_data": {"message": "secret-value", "error_code": 260},
        }
        with (
            patch.object(CONFIG.frontend, "protocol_recorder", self.options),
            patch.object(CONFIG.unittest, "is_raise_except", False),
            patch.object(CONFIG.unittest, "is_collect_request", False),
            patch(
                "core.log_manager.LogManager.create",
                return_value=LogWriter(logging.getLogger("trace-test")),
            ),
            patch("requests.Session.post", return_value=reply) as post,
        ):
            service = ServiceBase(self.config, Client, TcpService)
            try:
                service.start()
                with socket.create_connection(
                    ("127.0.0.1", service.config.listening_port), timeout=3
                ) as sock:
                    greeting = sock.recv(4096)
                    self.assertIn(b"\\challenge\\", greeting)
                    sock.sendall(
                        rb"\login\\challenge\secret-challenge\authtoken\secret-token\userid\1\profileid\1\partnerid\0\response\secret-proof\firewall\1\port\0000\productid\0\gamename\gmtest\sdkrevision\4\quiet\0\id\1\final"
                        + b"\\"
                    )
                    self.assertIn(b"\\err\\260\\", sock.recv(4096))
            finally:
                service.stop()
            post.assert_called_once()
        hello, login = self.rows()
        self.assertEqual(hello["connection_id"], login["connection_id"])
        self.assertNotEqual(hello["request_id"], login["request_id"])
        self.assertNotIn("secret-", json.dumps([hello, login]))
        self.assertNotIn(
            greeting.split(b"\\challenge\\")[1].split(b"\\")[0].decode(),
            json.dumps(hello),
        )
        self.assertEqual(login["error"], "GPLoginBadPasswordException")
        events = {row["stage"]: row for row in login["events"]}
        self.assertEqual(events["command"]["command"], "LoginHandler")
        self.assertEqual(events["backend_status"]["status"], 450)
        self.assertEqual(
            events["backend_response"]["payload"]["exception_data"]["error_code"], 260
        )
        self.assertIn(["err", 260], events["sent"]["fields"])
        self.assertTrue(events["exception"]["stack"])

    def test_disabled_filtered_and_broken_storage(self):
        client = self.client()
        recorder.configure(RecorderConfig())
        client.send_wire(b"one")
        recorder.configure(self.options.model_copy(update={"services": ("Chat",)}))
        client.send_wire(b"two")
        self.assertFalse(self.rows())
        invalid = self.root / "file"
        invalid.touch()
        recorder.configure(self.options.model_copy(update={"directory": str(invalid)}))
        with self.assertLogs("frontends.library.recorder", level="WARNING"):
            client.send_wire(b"three")
        assert isinstance(client.connection, Mock)
        self.assertEqual(client.connection.send.call_count, 3)

    def test_rotation(self):
        recorder.configure(
            self.options.model_copy(update={"max_bytes": 4096, "backups": 2})
        )
        client = self.client()
        for _ in range(55):
            client.send_wire(b"payload")
        files = list(self.root.iterdir())
        self.assertEqual(len(files), 3)
        for path in files:
            self.assertLessEqual(path.stat().st_size, 4096)
            for line in path.read_text().splitlines():
                self.assertTrue(json.loads(line)["events"])

    def test_concurrent_redaction(self):
        def send(i):
            client = self.client()
            client.send_wire(
                HttpData(
                    path="/secret-path",
                    headers={"Authorization": "secret-token"},
                    body="secret-body",
                )
            )
            client.send_wire(
                b"\\password\\secret-pw\\secret-name\\secret-value\\final\\"
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(send, range(12)))
        rows = self.rows()
        self.assertEqual(len(rows), 24)
        self.assertEqual(len({r["connection_id"] for r in rows}), 12)
        self.assertEqual(len({r["request_id"] for r in rows}), 24)
        self.assertNotIn("secret-", json.dumps(rows))

    def test_crypto_and_failed_decrypt(self):
        client = self.client()
        cipher = Mock()
        cipher.decrypt.return_value = b"\\ka\\\\final\\"
        client.crypto = cipher
        with (
            patch.object(client, "log_network_receving"),
            patch.object(client, "_create_switcher") as switch,
        ):
            switch.return_value.handle.side_effect = lambda: client.send_wire(
                b"secret-encrypted"
            )
            client.on_received(b"secret-incoming")
            cipher.decrypt.side_effect = ValueError("secret-message")
            with self.assertRaises(ValueError):
                client.on_received(b"secret-invalid")
        first, second = self.rows()
        self.assertEqual(
            [e["stage"] for e in first["events"]],
            ["ciphertext", "decoded", "encrypted", "sent"],
        )
        self.assertEqual(second["error"], "ValueError")
        self.assertNotIn("secret-", json.dumps([first, second]))
