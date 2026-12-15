"""Parse GameSpy Keymaster UDP frames. An SDK integer can be signed on the wire."""

import re
from itertools import cycle

from core.contracts.gcdkey import requests as shared
from frontends.gamespy.library.abstractions.contracts import RequestBase


def xcode(payload: bytes) -> bytes:
    return bytes(value ^ mask for value, mask in zip(payload, cycle(b"gamespy")))


def _number(value: str, *, signed: bool = True) -> int:
    if not re.fullmatch(r"-?[0-9]{1,10}", value):
        raise ValueError("invalid decimal")
    number = int(value)
    if not (-(1 << 31) if signed else 0) <= number <= 0xFFFFFFFF:
        raise ValueError("out of range")
    return number & 0xFFFFFFFF


class PacketRequest(RequestBase):
    @staticmethod
    def gs_parse(raw_request: object) -> "PacketRequest":
        if not isinstance(raw_request, bytes) or not 4 <= len(raw_request) <= 2048:
            raise ValueError("invalid frame size")
        frame = xcode(raw_request).decode("ascii")
        if frame.endswith("\\\0"):
            frame = frame[:-1]
        head, command, *tail = frame.split("\\")
        if head or not tail or "\0" in frame:
            raise ValueError("invalid command")
        command = command.lower()
        if command == "ka" and not any(tail):
            return KeepAlive()
        if not tail[0]:
            tail.pop(0)
        if tail and not tail[-1]:
            tail.pop()
        if len(tail) % 2 or len(set(tail[::2])) != len(tail) // 2:
            raise ValueError("invalid field list")
        fields = dict(zip(tail[::2], tail[1::2]))
        try:
            if command == "auth":
                return Auth(
                    product_id=_number(fields["pid"], signed=False),
                    user_ip=_number(fields["ip"]),
                    session_key=_number(fields["skey"]),
                    challenge=fields["ch"],
                    response=fields["resp"],
                )
            if command == "disc":
                return Disconnect(
                    product_id=_number(fields["pid"], signed=False),
                    key_hash=fields["cd"].lower(),
                    user_ip=_number(fields["ip"]),
                )
            if command in ("uon", "un"):
                return Reauth(
                    command_name=command,
                    session_key=_number(fields["skey"]),
                    proof=fields["proof"],
                )
            if command == "uoff":
                return Unavailable(session_key=_number(fields["skey"]))
        except KeyError as exc:
            raise ValueError("missing field") from exc
        raise ValueError("unknown command")


class Auth(shared.Auth, PacketRequest):
    pass


class Disconnect(shared.Disconnect, PacketRequest):
    pass


class Reauth(shared.Reauth, PacketRequest):
    pass


class Unavailable(shared.Unavailable, PacketRequest):
    pass


class KeepAlive(shared.KeepAlive, PacketRequest):
    pass
