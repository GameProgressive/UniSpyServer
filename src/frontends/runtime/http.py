"""Binary HTTP, legacy line delimiters and bounded chunked uploads."""

import re
from threading import BoundedSemaphore

from core.contracts.gateway import Request, Response
from core.contracts.listeners import ENDPOINTS
from frontends.library.network.http_handler import HttpClient, HttpHandler
from frontends.library.network.http_wire import RateLimit, request_headers, send_reply
from frontends.runtime import rpc

# Large telemetry uploads are buffered until the HTTP request is complete.
_buffers = BoundedSemaphore(2)


def read_body(handler: HttpHandler, limit: int) -> bytes:
    encodings = handler.headers.get_all("Transfer-Encoding", [])
    if not encodings:
        if "Content-Length" not in handler.headers:
            return b""
        return handler.read_body(limit)
    if (
        len(encodings) != 1
        or encodings[0].lower().strip() != "chunked"
        or "Content-Length" in handler.headers
    ):
        raise ValueError("Ambiguous transfer encoding")
    result = bytearray()
    for _ in range(65536):
        line = handler.rfile.readline(128)
        if not re.fullmatch(rb"[0-9a-fA-F]{1,8}\r?\n", line):
            raise ValueError("Invalid chunk length")
        size = int(line, 16)
        if len(result) + size > limit:
            raise OverflowError
        payload = handler.rfile.read(size)
        if len(payload) != size or handler.rfile.readline(3) not in (b"\n", b"\r\n"):
            raise ValueError("Malformed chunk boundary")
        if not size:
            return bytes(result)
        result.extend(payload)
    raise OverflowError


class Client(HttpClient):
    limiter: RateLimit

    def _serve(self, handler: HttpHandler) -> Response | None:
        ip = self.connection.remote_ip
        if not self.limiter.accept(ip):
            return Response(status=429)
        name = self.server_config.server_name
        spec = ENDPOINTS[name]
        path, _, query = handler.path.partition("?")
        headers = request_headers(handler.headers)
        if handler.headers.get("Expect", "").lower() == "100-continue":
            handler.wfile.write(b"HTTP/1.1 100 Continue\r\n\r\n")
        large = spec.limit > 2 * 1024**2 and (
            "Content-Length" in handler.headers
            or "Transfer-Encoding" in handler.headers
        )
        if large and not _buffers.acquire(blocking=False):
            return Response(status=503)
        try:
            body = read_body(handler, spec.limit)
            request = Request(
                method=handler.command,
                path=path,
                query=query,
                headers=headers,
                body=body,
                client_ip=ip,
                client_port=self.connection.remote_port,
                server_ip=handler.connection.getsockname()[0],
                server_port=self.server_config.listening_port,
            )
            if name == "PublicAPI" and path == "/v1/events" and request.method == "GET":
                from frontends.public_api.protocols.service.applications.events import (
                    stream,
                )

                return stream(self.server_config.server_id, handler, request)
            return rpc.exchange(name, request, self.server_config.server_id)
        finally:
            if large:
                _buffers.release()

    def on_http_request(self, handler: HttpHandler) -> None:
        try:
            reply = self._serve(handler)
        except ValueError:
            reply = Response(status=400)
        except OverflowError:
            reply = Response(status=413)
        except TimeoutError:
            reply = Response(status=408)
        except ConnectionError:
            return
        try:
            if reply is not None:
                send_reply(handler, reply)
        except (TimeoutError, ConnectionError):
            pass
