import ast
import unittest
from unittest.mock import Mock

from frontends.library.abstractions.client import ClientBase


class RawLogTests(unittest.TestCase):
    def test_repr_round_trip(self):
        client = ClientBase.__new__(ClientBase)
        client.logger = Mock()
        client._log_prefix = "[test]"
        client.is_log_raw = True
        for direction, log in (
            ("recv", client.log_network_receving),
            ("send", client.log_network_sending),
            ("cast", client.log_network_broadcast),
        ):
            for frame in (b"", b"ABC", b"\xfe\xfd\x00A\r\n", bytes(range(256)) * 10):
                with self.subTest(direction=direction, length=len(frame)):
                    log(frame)
                    line = client.logger.info.call_args.args[0]
                    prefix = f"{'[test]':<23} {f'[{direction}]':<12}: "
                    self.assertEqual(line, prefix + repr(frame))
                    self.assertEqual(ast.literal_eval(line[len(prefix) :]), frame)
                    self.assertEqual(len(line.splitlines()), 1)

    def test_plain_messages_align_with_network_payloads(self):
        client = ClientBase.__new__(ClientBase)
        client.logger = Mock()
        client.is_log_raw = True
        for endpoint in ("[127.0.0.1:80]", "[255.255.255.255:65535]"):
            client._log_prefix = endpoint
            client.log_network_receving(b"hello")
            reference = client.logger.info.call_args.args[0]
            for level in ("debug", "info", "warn"):
                with self.subTest(endpoint=endpoint, level=level):
                    getattr(client, f"log_{level}")("client: received connect packet")
                    line = getattr(client.logger, level).call_args.args[0]
                    self.assertEqual(line.index(": "), reference.index(": "))
                    self.assertEqual(
                        line, endpoint.ljust(36) + ": client: received connect packet"
                    )
