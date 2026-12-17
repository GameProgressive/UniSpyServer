import socket
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from core.configs import CONFIG
from core.contracts.gateway import Delivery, Response
from core.contracts.listeners import ENDPOINTS
from core.settings import runtime_options
from frontends.deployments import launcher
from frontends.library.network.stream import Channel, Peers, packet_size
from frontends.library.transport import gateway

HOST = "127.0.0.1"


class GatewayTests(unittest.TestCase):
    def test_selection_and_limits(self):
        with patch.dict(
            runtime_options, UNISPY_SCE_SERVICES="dme,np", UNISPY_DME_BIND="[::1]:5000"
        ):
            self.assertEqual(
                launcher.selected("sce"), ["DME", "DMEUDP", "DMENat", "NP", "NPUDP"]
            )
            self.assertEqual(CONFIG.servers["DME"].listening_port, 10079)
        for host, port in (("0.0.0.0", 4321), ("127.0.0.1", 65535)):
            with (
                patch.object(CONFIG.servers["CNCMangler"], "listening_address", host),
                patch.object(CONFIG.servers["CNCMangler"], "listening_port", port),
                self.assertRaises(ValueError),
            ):
                launcher.build(["CNCMangler"], "ea", True)
        with (
            patch.dict(runtime_options, UNISPY_EA_SERVICES="DME"),
            self.assertRaises(ValueError),
        ):
            launcher.selected("ea")
        for name, data in (
            ("FESL", b"fsys" + bytes(8)),
            ("MLS", b"\x80\x01\x20"),
            ("NP", bytes(5)),
        ):
            with self.assertRaises(ValueError):
                packet_size(ENDPOINTS[name], bytearray(data))
        self.assertEqual(packet_size(ENDPOINTS["MLS"], bytearray(b"\x80\1\0")), 8)
        self.assertIsNone(packet_size(ENDPOINTS["NP"], bytearray(b"\x01")))
        with self.assertRaises(ValidationError):
            Delivery(host="some.domain", port=9)
        with self.assertRaises(ValidationError):
            Response(cookies=["x=a\nother: bad"])

    def test_http_boundaries(self):
        with (
            patch.dict(
                runtime_options,
                UNISPY_EA_SERVICES="Crysis2",
            ),
            patch.object(CONFIG.servers["Crysis2"], "listening_port", 0),
        ):
            (service,) = launcher.services("ea")
        self.addCleanup(service.stop)
        service.start()

        def raw(body):
            with socket.create_connection(
                (HOST, service.config.listening_port), timeout=3
            ) as sock:
                sock.sendall(
                    b"POST /test?query=c HTTP/1.0\r\nTransfer-Encoding: chunked\r\nX-Forwarded-For: 192.0.2.20\r\n"
                    + body
                )
                sock.shutdown(socket.SHUT_WR)
                with sock.makefile("rb") as stream:
                    return stream.read()

        with patch.object(
            gateway.GatewayClient,
            "exchange",
            autospec=True,
            return_value=Response(body=b"OK", cookies=["one=1", "two=2"]),
        ) as send:
            self.assertIn(b"400", raw(b"Content-Length: 2\r\n\r\nxx"))
            self.assertIn(b"400", raw(b"\r\n1\r\nzX\r\n0\r\n\r\n"))
            self.assertIn(b"413", raw(b"\r\n4000001\r\n"))
            send.assert_not_called()
            reply = raw(b"\r\n2\r\nab\r\n1\r\n\xff\r\n0\r\n\r\n")
            self.assertTrue(reply.endswith(b"\r\n\r\nOK"))
            self.assertEqual(reply.count(b"Set-Cookie:"), 2)
            envelope = send.call_args.args[1]
            self.assertEqual(envelope.client_ip, HOST)
            self.assertNotIn("x-forwarded-for", envelope.headers)
            self.assertEqual(envelope.body, b"ab\xff")

    def test_delivery_scopes_and_wildcard(self):
        peers = Peers()
        with (
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender,
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver,
        ):
            sender.bind(("0.0.0.0", 0))
            receiver.bind((HOST, 0))
            receiver.settimeout(2)
            peers.bind(ENDPOINTS["DMEUDP"], sender)
            message = Delivery(
                host=HOST,
                port=receiver.getsockname()[1],
                source_port=sender.getsockname()[1],
                body=b"udp",
            )
            peers.deliver(
                ENDPOINTS["NP"], HOST, message.model_copy(update={"body": b"wrong"})
            )
            peers.deliver(ENDPOINTS["DME"], HOST, message)
            self.assertEqual(receiver.recv(10), b"udp")
        a, b = socket.socketpair()
        with a, b:
            b.settimeout(2)
            peers.track("ea", "key", Channel(a))
            peers.deliver(
                ENDPOINTS["NP"], HOST, Delivery(connection_id="key", body=b"wrong")
            )
            peers.deliver(
                ENDPOINTS["Theater"],
                HOST,
                Delivery(connection_id="key", body=b"ok", close=True),
            )
            self.assertEqual(b.recv(10), b"ok")
            self.assertEqual(b.recv(10), b"")


class BoundaryTests(unittest.TestCase):
    def test_dwc_decodes_terminal_without_forwarding_frame(self):
        import struct

        from core.contracts.nintendo_wifi_connection.http import (
            Request as ConsoleRequest,
        )
        from core.contracts.nintendo_wifi_connection.http import (
            Response as ConsoleResponse,
        )
        from core.contracts.nintendo_wifi_connection.services import ServiceName
        from frontends.nintendo_wifi_connection.protocols.pokemon_global_terminal.contracts.terminal import (
            crypt_gen4,
        )
        from frontends.tests.support.replay import console as dispatch

        frame = struct.pack("<IBB2xI", 320, 0xF0, 77, 1234) + bytes(308)

        def post(path, envelope):
            self.assertNotIn("body", envelope)
            self.assertEqual(envelope["command"]["pid"], 1234)
            self.assertEqual(envelope["command"]["op"], 0xF0)
            return ConsoleResponse(body=b"OK")

        response = dispatch(
            ServiceName.GEN4,
            ConsoleRequest(method="TCP", path="/gen4", body=crypt_gen4(frame)),
            post,
        )
        self.assertEqual(
            crypt_gen4(response.body), struct.pack("<IBB", 8, 0xF0, 77) + b"OK"
        )
