import logging
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from core.configs import CONFIG
from core.log_manager import LogWriter
from frontends.gamespy.library.abstractions.connections import ServerParams
from frontends.gamespy.library.exceptions.general import UniSpyException
from frontends.gamespy.library.network.http_handler import HttpService
from frontends.gamespy.protocols.web_services.applications import sake_files as wire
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


class FileHttpTests(FileHttpCase):
    def test_reject_invalid_requests_before_forwarding(self):
        path = _UPLOAD + "?gameid=1&pid=2"
        with patch.object(wire.backend, "post") as send:
            self.send("GET", _UPLOAD, status=405, result=1)
            self.send("POST", _DOWNLOAD, status=405, result=1)
            self.send(
                "GET", _DOWNLOAD + "?gameid=1&pid=2&fileid=0", status=400, result=3
            )
            self.send("POST", path + "&pid=2", status=400, result=3)
            self.send("POST", path + "&fileid=1", status=400, result=3)
            self.send("POST", path, b"raw", status=400, result=2)
            self.send("POST", path, multipart(b"A") * 2, _HEADERS, status=400, result=2)
            self.send(
                "POST", path, multipart(b"A")[:-7], _HEADERS, status=400, result=2
            )
            with patch.object(wire, "MAX_UPLOAD_BYTES", 3):
                self.send(
                    "POST", path, multipart(b"abcd"), _HEADERS, status=413, result=5
                )
                self.send(
                    "POST",
                    path,
                    headers={"Content-Length": "99999999"},
                    status=413,
                    result=5,
                )
            send.assert_not_called()

    def test_backend_unavailable(self):
        with patch.object(wire.backend, "post", side_effect=UniSpyException("offline")):
            self.send(
                "POST",
                _UPLOAD + "?gameid=1&pid=2",
                multipart(_BYTES),
                _HEADERS,
                status=500,
                result=6,
            )

    def test_busy_listener_releases_workers(self):
        with patch.object(wire, "_TRANSFERS", threading.BoundedSemaphore(0)):
            self.send(
                "GET", _DOWNLOAD + "?gameid=1&pid=2&fileid=3", status=500, result=6
            )
