from itertools import cycle

from pydantic import Field

import frontends.gamespy.library.abstractions.contracts as lib
from frontends.gamespy.library.abstractions.contracts import (
    ResponseBase as ResponseBase,
)

from ..aggregates.enums import CommandName
from ..aggregates.exceptions import PacketError


def xcode(payload: bytes) -> bytes:
    return bytes(value ^ mask for value, mask in zip(payload, cycle(b"gamespy")))


class RequestBase(lib.RequestBase):
    fields: dict[str, str] = Field(default_factory=dict, exclude=True, repr=False)

    @staticmethod
    def gs_parse(raw_request: object) -> "RequestBase":
        if isinstance(raw_request, RequestBase):
            return raw_request
        if not isinstance(raw_request, bytes) or not 4 <= len(raw_request) <= 2048:
            raise PacketError("invalid frame size")
        frame = xcode(raw_request).decode("ascii")
        if frame.endswith("\\\0"):
            frame = frame[:-1]
        head, command, *tail = frame.split("\\")
        if head or not tail or "\0" in frame:
            raise PacketError("invalid command")
        command = command.lower()
        if command == CommandName.KA and not any(tail):
            return RequestBase(raw_request="", command_name=command)
        if not tail[0]:
            tail.pop(0)
        if tail and not tail[-1]:
            tail.pop()
        if len(tail) % 2 or len(set(tail[::2])) != len(tail) // 2:
            raise PacketError("invalid field list")
        if command == CommandName.KA:
            raise PacketError("invalid keepalive")
        fields = dict(zip(tail[::2], tail[1::2]))
        return RequestBase(raw_request="", command_name=command, fields=fields)

    def required(self, key: str) -> str:
        try:
            return self.fields[key]
        except KeyError as exc:
            raise PacketError("missing field") from exc
