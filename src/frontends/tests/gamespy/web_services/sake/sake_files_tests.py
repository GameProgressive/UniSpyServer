import threading
from unittest.mock import patch

from frontends.gamespy.library.exceptions.general import UniSpyException
from frontends.gamespy.protocols.web_services.applications import sake_files as wire

from .sake_files_fixtures import (
    _BYTES,
    _DOWNLOAD,
    _HEADERS,
    _UPLOAD,
    FileHttpCase,
    multipart,
)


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
