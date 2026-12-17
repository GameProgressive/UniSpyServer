import struct
import unittest

from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.abstractions.contracts import RequestBase
from frontends.gamespy.protocols.web_services.modules.atlas.dime import decode


class WireTests(unittest.TestCase):
    def test_dime_boundaries(self):
        def part(flags, kind, name, media, data):
            return struct.pack(
                ">BBHHHI", flags, kind, 0, len(name), len(media), len(data)
            ) + b"".join(item + bytes(-len(item) % 4) for item in (name, media, data))

        first = part(
            12,
            32,
            b"cid:id0",
            b"http://schemas.xmlsoap.org/soap/envelope/",
            b"<Envelope/>",
        )
        second = part(10, 16, b"report", b"application/bin", b"\xff\0a")
        packet = first + second
        self.assertEqual(decode(packet), ("<Envelope/>", b"\xff\0a"))
        for invalid in (
            first,
            second,
            packet[:-1],
            packet + b"!",
            packet.replace(b"report", b"broken"),
            b"\x0d" + packet[1:],
        ):
            with self.assertRaises(ValueError):
                decode(invalid)

    def test_json_boundary(self):
        for action in (
            "LoginProfile",
            "GetMyRecords",
            "ExecuteAdapter",
            "GetPlayerStats",
            "CreateSession",
        ):
            raw = HttpData(
                path="/",
                headers={},
                body=f"<Envelope><Body><{action}><gameid>1</gameid></{action}></Body></Envelope>",
            )
            request = RequestBase.gs_parse(raw)
            self.assertEqual(request.request_dict, {"gameid": "1"})
            self.assertEqual(request.raw_request.body, "")
            self.assertNotIn("<Envelope>", request.model_dump_json())
