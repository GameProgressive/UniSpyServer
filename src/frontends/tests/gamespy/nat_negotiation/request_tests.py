import ast
from unittest import TestCase
from unittest.mock import Mock

from frontends.gamespy.protocols.nat_negotiation.aggregates.enums import NatClientIndex
from frontends.gamespy.protocols.nat_negotiation.contracts.requests import (
    ConnectAckRequest,
)


class ContractTests(TestCase):
    def test_logged_connect_ack_is_a_bytes_literal(self):
        from .mock_objects import create_client

        client = create_client()
        client.logger = Mock()
        raw = b"\xfd\xfc\x1efj\xb2\x04\x06\x00\x00\x02\x9a\x00\x01\x00\x00\xd8\xf2@\x00\x00"
        client.log_network_receving(raw)
        literal = client.logger.info.call_args.args[0].split("[recv]      : ", 1)[1]
        self.assertEqual(literal, repr(raw))
        copied = ast.literal_eval(literal)
        self.assertEqual(copied, raw)
        request = ConnectAckRequest.gs_parse(copied)
        self.assertEqual(request.client_index, NatClientIndex.GAME_SERVER)

    def test_connect_ack(self):
        raws = [
            b"\xfd\xfc\x1efj\xb2\x04\x06\x00\x00\x02\x9a\x00\x01\x00\x00\xd8\xf2@\x00\x00",
            b"\xfd\xfc\x1efj\xb2\x04\x06\x00\x00\x02\x9aj\x01\x04\x07\x00\x00\x02\x9a\xac",
            b"\xfd\xfc\x1efj\xb2\x04\x06\x00\x00\x02\x9aj\x01\x04\x07\x00\x00\x02\x9a\xac",
            b"\xfd\xfc\x1efj\xb2\x04\x06\x00\x00\x02\x9a@\x01\x00\x00\xc0\xf28o\xfd",
        ]
        for raw in raws:
            r = ConnectAckRequest.gs_parse(raw)
            self.assertEqual(r.client_index, NatClientIndex.GAME_SERVER)
