"""HTTP request metadata, per-peer admission and safe binary responses."""

from email.message import Message
from threading import Lock
from time import monotonic
from typing import Protocol

from core.contracts.gateway import Response

from .http_handler import HttpHandler


class BinaryReply(Protocol):
    status: int
    headers: dict[str, str]
    body: bytes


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
    "range",
    "if-range",
    "accept",
    "cookie",
    "x-svomac",
    "referer",
    "origin",
    "last-event-id",
    "x-requested-with",
    "content-encoding",
    "x-api-key",
    "sessiontoken",
    "gamename",
    "gameid",
    "x-session-token",
    "x-gamespy-session-token",
    "x-unispy-token",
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
            raise ValueError("Request limit cannot be negative")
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


def send_reply(handler: HttpHandler, reply: BinaryReply) -> None:
    handler.close_connection = True
    if hasattr(handler, "conn"):
        body = (
            b""
            if handler.command == "HEAD" or reply.status in (204, 304)
            else reply.body
        )
        handler.conn._client.log_network_sending(body)
    handler.send_response_only(reply.status)
    for name, value in reply.headers.items():
        if name.lower() not in _HOP:
            handler.send_header(name, value)
    if isinstance(reply, Response):
        for cookie in reply.cookies:
            handler.send_header("Set-Cookie", cookie)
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
