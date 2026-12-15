"""Blaze Redirector component 5, GetServerInstance command 1."""

import re
from ipaddress import ip_address

from sqlalchemy.orm import Session

from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.ea.blaze import FireFrame
from core.contracts.gateway import Response

from .data import destination
from .requests import BlazeRedirectorRequest
from .responses import BlazeRedirectorResponse

_DNS_LABEL = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")


def _tag(name: str, kind: int) -> bytes:
    # Fire's TDF tags pack four six-bit characters, followed by the type.
    packed = sum((ord(c) - 32) << (18 - 6 * i) for i, c in enumerate(name))
    return packed.to_bytes(3, "big") + bytes([kind])


def _varint(value: int) -> bytes:
    if value < 0:
        raise ValueError("Expected an unsigned TDF integer")
    # Bit 6 of the first byte is reserved for the sign.
    out = bytearray([value & 0x3F])
    value >>= 6
    while value:
        out[-1] |= 0x80
        out.append(value & 0x7F)
        value >>= 7
    return bytes(out)


def instance_payload(host: str, port: int, secure: bool) -> bytes:
    if not 1 <= port <= 65535 or not 1 <= len(host) <= 254:
        raise ValueError("Invalid server address")
    try:
        ip_address(host)
    except ValueError:
        if not all(
            _DNS_LABEL.fullmatch(label) for label in host.removesuffix(".").split(".")
        ):
            raise ValueError("Invalid Blaze hostname") from None
    if "%" in host:
        raise ValueError("Scoped addresses cannot be advertised")
    endpoint = host.encode("ascii") + b"\0"
    return (
        _tag("ADDR", 6)
        + b"\0"
        + _tag("VALU", 3)
        + _tag("HOST", 1)
        + _varint(len(endpoint))
        + endpoint
        + _tag("PORT", 0)
        + _varint(port)
        + b"\0"
        + _tag("SECU", 0)
        + bytes([secure])
    )


class BlazeRedirectorHandler(HandlerBase[BlazeRedirectorRequest]):
    _request: BlazeRedirectorRequest
    _result: Response
    response: BlazeRedirectorResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request)

    def _process(self, db: Session, request: BlazeRedirectorRequest) -> Response:
        if request.method in ("OPEN", "CLOSE"):
            return Response()
        if request.method != "TCP":
            return Response(status=405, close=True)
        try:
            frame = FireFrame.parse(request.body)
        except ValueError:
            return Response(status=400, close=True)
        if (frame.message_type, frame.component, frame.command) != (0, 5, 1):
            # Other components do not receive replies on a redirector connection.
            return Response()
        try:
            payload = instance_payload(*destination())
        except (KeyError, ValueError):
            return Response(status=503, close=True)
        reply = frame.model_copy(
            update={"message_type": 1, "error": 0, "payload": payload}
        )
        return Response(body=reply.build())
