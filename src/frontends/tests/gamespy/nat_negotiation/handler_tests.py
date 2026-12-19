import unittest

import responses

from frontends.gamespy.library.configs import CONFIG
from frontends.gamespy.protocols.nat_negotiation.aggregates.enums import (
    CommandName,
    NatClientIndex,
    NatPortType,
)
from frontends.gamespy.protocols.nat_negotiation.applications.handlers import (
    AddressCheckHandler,
    ErtAckHandler,
    InitHandler,
    NatifyHandler,
)
from frontends.gamespy.protocols.nat_negotiation.contracts.requests import (
    AddressCheckRequest,
    ErtAckRequest,
    InitRequest,
    NatifyRequest,
    PreInitRequest,
)
from .mock_objects import create_client

CONFIG.unittest.is_raise_except = True


class HandlerTests(unittest.TestCase):
    @responses.activate
    def test_init(self):
        raw = b'\xfd\xfc\x1efj\xb2\x03\x00\x00\x00\x03\t\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'

        client = create_client()

        # test request parsing
        data = InitRequest.gs_parse(raw)
        request = InitRequest.model_validate(data)
        self.assertEqual(777, request.cookie)
        self.assertEqual(CommandName.INIT, request.command_name)
        self.assertEqual(NatClientIndex.GAME_CLIENT, request.client_index)
        self.assertEqual(False, request.use_game_port)
        self.assertEqual(3, request.version)
        self.assertEqual(NatPortType.NN1, request.port_type)
        handler = InitHandler(client, request)
        handler.handle()

        # test response constructing
        self.assertTrue(
            handler._response.sending_buffer
            == b"\xfd\xfc\x1efj\xb2\x03\x01\x00\x00\x03\t\x01\x00\x00\xc0\xa8\x00\x01\x00\x01"
        )

    @responses.activate
    def test_address_check(self):
        raw = b'\xfd\xfc\x1efj\xb2\x03\n\x00\x00\x03\t\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'

        request = AddressCheckRequest.gs_parse(raw)
        self.assertEqual(777, request.cookie)
        self.assertEqual(CommandName.ADDRESS_CHECK, request.command_name)
        self.assertEqual(NatClientIndex.GAME_CLIENT, request.client_index)
        self.assertEqual(False, request.use_game_port)
        self.assertEqual(3, request.version)
        self.assertEqual(NatPortType.NN1, request.port_type)

        client = create_client()
        handler = AddressCheckHandler(client, request)
        handler.handle()

        self.assertTrue(
            handler._response.sending_buffer
            == b"\xfd\xfc\x1efj\xb2\x03\x0b\x00\x00\x03\t\x01\x00\x00\xc0\xa8\x00\x01\x00\x01"
        )

    @responses.activate
    def test_ert_ack(self):
        raw = b'\xfd\xfc\x1efj\xb2\x03\x03\x00\x00\x03\t\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'
        data = ErtAckRequest.gs_parse(raw)
        request = ErtAckRequest.model_validate(data)
        self.assertEqual(777, request.cookie)
        self.assertEqual(CommandName.ERT_ACK, request.command_name)
        self.assertEqual(NatClientIndex.GAME_CLIENT, request.client_index)
        self.assertEqual(3, request.version)
        self.assertEqual(False, request.use_game_port)
        self.assertEqual(NatPortType.NN1, request.port_type)
        client = create_client()

        handler = ErtAckHandler(client, request)
        handler.handle()
        self.assertTrue(
            handler._response.sending_buffer
            == b"\xfd\xfc\x1efj\xb2\x03\x03\x00\x00\x03\t\x01\x00\x00\xc0\xa8\x00\x01\x00\x01"
        )

    @responses.activate
    def test_natify(self):
        raw = b'\xfd\xfc\x1efj\xb2\x03\x0c\x00\x00\x03\t\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'
        date = NatifyRequest.gs_parse(raw)
        request = NatifyRequest.model_validate(date)
        self.assertEqual(777, request.cookie)
        self.assertEqual(CommandName.NATIFY_REQUEST, request.command_name)
        self.assertEqual(NatClientIndex.GAME_CLIENT, request.client_index)
        self.assertEqual(3, request.version)
        self.assertEqual(False, request.use_game_port)
        self.assertEqual(NatPortType.NN1, request.port_type)
        client = create_client()

        handler = NatifyHandler(client, request)
        handler.handle()
        self.assertTrue(
            handler._response.sending_buffer
            == b"\xfd\xfc\x1efj\xb2\x03\x02\x00\x00\x03\t\x01\x00\x00\xc0\xa8\x00\x01\x00\x01"
        )

    @responses.activate
    def test_preinit(self):
        raw = b'\xfd\xfc\x1efj\xb2\x04\x0f\xb5\xe0\x95*\x00$8\xb2\xb3^'

        data = PreInitRequest.gs_parse(raw)
        request = PreInitRequest.model_validate(data)
        self.assertEqual(3051394346, request.cookie)
        self.assertEqual(CommandName.PRE_INIT, request.command_name)
        self.assertEqual(4, request.version)
        self.assertEqual(36, request.state)


if __name__ == "__main__":
    unittest.main()
