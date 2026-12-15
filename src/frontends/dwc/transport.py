"""DWC HTTP and Global Terminal framing. Gameplay and storage live in the backend."""

import os
import socket
import socketserver
import struct
from email.message import Message
from threading import Lock
from time import monotonic

from pydantic import ValidationError

from core.configs import CONFIG
from core.contracts.dwc.http import MAX_REPLY, Request, Response
from core.contracts.dwc.services import GENERATIONS, ServiceName, body_limit
from core.exceptions.general import UniSpyException
from frontends.library.network.backend_client import backend
from frontends.library.network.http_handler import HttpClient, HttpHandler

# Never trust a client-supplied forwarding address or forward transport credentials.
_HEADERS = (
    "host",
    "content-type",
    "if-none-match",
    "if-modified-since",
    "authorization",
    "soapaction",
    "user-agent",
    "accept-language",
)
_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
    "content-length",
}


class RateLimit:
    """Bound both the request count per peer and the peer map per listener."""

    def __init__(self, limit: int):
        if limit < 0:
            raise ValueError("DWC request limit cannot be negative")
        self.limit = limit
        self._lock = Lock()
        self._second = 0
        self._peers: dict[str, int] = {}

    def accept(self, ip: str) -> bool:
        if self.limit == 0:
            return True
        with self._lock:
            second = int(monotonic())
            if second != self._second:
                self._peers.clear()
                self._second = second
            count = self._peers.get(ip, 0)
            if count >= self.limit or (count == 0 and len(self._peers) >= 16384):
                return False
            self._peers[ip] = count + 1
            return True


def request_headers(message: Message) -> dict[str, str]:
    result = {}
    for name in _HEADERS:
        values = message.get_all(name, [])
        if len(values) == 1:
            result[name] = values[0]
        elif len(values) > 1:
            if name == "if-none-match":
                result[name] = ", ".join(values)
            elif name != "if-modified-since":
                raise ValueError("Duplicate request header")
    return result


def exchange(service: ServiceName, request: Request) -> Response:
    """The caller token authenticates the frontend, independently of console auth."""
    try:
        with backend.post(
            f"{CONFIG.backend.http_url}/internal/dwc/{service}",
            data=request.model_dump_json().encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + os.environ["UNISPY_DWC_RPC_TOKEN"],
            },
            timeout=(2, 30),
        ) as reply:
            if reply.status_code != 200 or len(reply.content) > 2 * MAX_REPLY:
                return Response(status=502)
            return Response.model_validate_json(reply.content)
    except (UniSpyException, ValidationError):
        # A lost reply may follow a committed upload or trade. Never retry here.
        return Response(status=502)


def _http_request(handler: HttpHandler, service: ServiceName, ip: str) -> Request:
    path, _, query = handler.path.partition("?")
    headers = request_headers(handler.headers)
    if "Transfer-Encoding" in handler.headers:
        raise ValueError("Ambiguous message framing")
    data = b""
    if handler.command in {"POST", "PUT"} or "Content-Length" in handler.headers:
        data = handler.read_body(body_limit(service, path))
    return Request.model_validate(
        {
            "method": handler.command,
            "path": path,
            "query": query,
            "client_ip": ip,
            "headers": headers,
            "body": data,
        }
    )


def send_reply(handler: HttpHandler, reply: Response) -> None:
    handler.close_connection = True
    handler.send_response_only(reply.status)
    for name, value in reply.headers.items():
        if name.lower() not in _HOP:
            handler.send_header(name, value)
    # HEAD reports the GET entity length. 204 and 304 have no payload.
    if reply.status not in (204, 304):
        length = str(len(reply.body))
        if handler.command == "HEAD":
            # The asset store can answer HEAD without loading its bytea.
            length = reply.headers.get("Content-Length", length)
        handler.send_header("Content-Length", length)
    handler.send_header("Connection", "close")
    handler.end_headers()
    if handler.command != "HEAD" and reply.status not in (204, 304):
        handler.wfile.write(reply.body)


class Client(HttpClient):
    limiter: RateLimit

    def on_http_request(self, handler: HttpHandler) -> None:
        ip = self.connection.remote_ip
        service = ServiceName(self.server_config.server_name)
        try:
            if not self.limiter.accept(ip):
                reply = Response(status=429)
            elif handler.command not in {"GET", "POST", "DELETE", "HEAD", "PUT"}:
                reply = Response(status=405)
            else:
                request = _http_request(handler, service, ip)
                reply = exchange(service, request)
        except ValueError:
            reply = Response(status=400)
        except OverflowError:
            reply = Response(status=413)
        except TimeoutError:
            reply = Response(status=408)
        except ConnectionError:
            return
        try:
            send_reply(handler, reply)
        except (ConnectionError, TimeoutError):
            pass


def _receive(sock: socket.socket, size: int) -> bytes:
    deadline = monotonic() + 5
    data = bytearray()
    while len(data) < size:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError
        sock.settimeout(remaining)
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError
        data.extend(chunk)
    return bytes(data)


class TerminalHandler(socketserver.BaseRequestHandler):
    service: ServiceName
    limiter: RateLimit

    def handle(self) -> None:
        ip = self.client_address[0]
        if not self.limiter.accept(ip):
            return
        try:
            prefix = _receive(self.request, 4)
            length = struct.unpack("<I", prefix)[0]
            if not 320 <= length <= 7820:
                return
            message = Request(
                method="TCP",
                path=GENERATIONS[self.service],
                client_ip=ip,
                body=prefix + _receive(self.request, length - 4),
            )
            reply = exchange(self.service, message)
            if reply.status == 200:
                self.request.settimeout(5)
                self.request.sendall(reply.body)
        except (EOFError, OSError):
            return
