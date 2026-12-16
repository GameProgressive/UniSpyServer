import logging
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from core.configs import CONFIG
from core.log_manager import LogWriter
from frontends.gamespy.library.abstractions.connections import ServerParams
from frontends.gamespy.library.network.http_handler import HttpService
from frontends.gamespy.protocols.web_services.applications.client import Client

_UPLOAD = "/SakeFileServer/upload.aspx"

_DOWNLOAD = "/SakeFileServer/download.aspx"

_BOUNDARY = "Qr4G823s23d---<<><><<<>--7d118e0536"

_HEADERS = {"Content-Type": f"multipart/form-data; boundary={_BOUNDARY}"}

_BYTES = b"\x00\xff\xfe\r\n" + b"--" + _BOUNDARY.encode() + b"suffix\n\x80\r\n"


def multipart(payload: bytes) -> bytes:
    return (
        (
            f'--{_BOUNDARY}\r\nContent-Disposition: form-data; name="picture"; '
            'filename="picture.image"\r\nContent-Type: image/jpeg\r\n\r\n'
        ).encode()
        + payload
        + f"\r\n--{_BOUNDARY}--\r\n".encode()
    )


class FileHttpCase(unittest.TestCase):
    def setUp(self):
        cfg = CONFIG.servers["WebServices"].model_copy(
            update={"listening_address": "127.0.0.1", "listening_port": 0}
        )
        params = ServerParams(
            cfg, Client, LogWriter(logging.getLogger("sake-file-test"))
        )
        service = HttpService(params)
        service.start()
        self.addCleanup(service.stop)
        assert isinstance(service._server, ThreadingHTTPServer)
        self.port = service._server.server_port

    def send(self, method, path, body=b"", headers=None, *, status=200, result=0):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=4)
        try:
            conn.request(method, path, body, headers or {})
            reply = conn.getresponse()
            data = reply.read()
            fields = dict(reply.getheaders())
        finally:
            conn.close()
        self.assertEqual(reply.status, status)
        self.assertEqual(fields["Sake-File-Result"], str(result))
        self.assertEqual(int(fields["Content-Length"]), len(data))
        if result:
            self.assertNotIn("Sake-File-Id", fields)
            self.assertEqual(data, b"")
        return fields, data
