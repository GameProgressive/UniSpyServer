"""Blaze Fire frame boundaries and identity fields."""

from core.settings import runtime_options
import struct

from pydantic import BaseModel, ConfigDict, Field

_BASE = struct.Struct(">HHHHBBH")
_JUMBO = 1
_CONTEXT = 2
_WIDE = 8


def frame_size(data: bytes | bytearray) -> int | None:
    """Return total packet length as soon as the length words are present."""
    if len(data) < _BASE.size:
        return None
    flags = data[9] >> 4
    length = int.from_bytes(data[:2], "big")
    header = _BASE.size
    if flags & _JUMBO:
        if len(data) < header + 2:
            return None
        length |= int.from_bytes(data[header : header + 2], "big") << 16
        header += 2
    if flags & _CONTEXT:
        header += 8 if flags & _WIDE else 4
    limit = int(
        runtime_options.get("UNISPY_BLAZE_REDIRECTOR_MAX_FRAME_BYTES", "1048576")
    )
    if limit <= 0 or length > limit:
        raise ValueError("Invalid Blaze payload length")
    return header + length


class FireFrame(BaseModel):
    """The two big-endian context words appear least significant word first."""

    model_config = ConfigDict(frozen=True)
    component: int = Field(ge=0, le=65535)
    command: int = Field(ge=0, le=65535)
    error: int = Field(default=0, ge=0, le=65535)
    message_type: int = Field(default=0, ge=0, le=15)
    user: int = Field(default=0, ge=0, le=15)
    sequence: int = Field(ge=0, lt=1 << 20)
    context: int | None = Field(default=None, ge=0, lt=1 << 64)
    payload: bytes = Field(default=b"", repr=False)

    @classmethod
    def parse(cls, packet: bytes) -> "FireFrame":
        if frame_size(packet) != len(packet):
            raise ValueError("Expected one complete Fire frame")
        _, component, command, error, kind, number, low = _BASE.unpack_from(packet)
        flags = number >> 4
        offset = _BASE.size + (2 if flags & _JUMBO else 0)
        context = None
        if flags & _CONTEXT:
            context = struct.unpack_from(">I", packet, offset)[0]
            offset += 4
            if flags & _WIDE:
                context |= struct.unpack_from(">I", packet, offset)[0] << 32
                offset += 4
        return cls(
            component=component,
            command=command,
            error=error,
            message_type=kind >> 4,
            user=kind & 15,
            sequence=((number & 15) << 16) | low,
            context=context,
            payload=packet[offset:],
        )

    def build(self) -> bytes:
        length = len(self.payload)
        extra = bytearray()
        flags = 0
        if length >= 65536:
            flags |= _JUMBO
            extra.extend(struct.pack(">H", length >> 16))
        if self.context is not None:
            flags |= _CONTEXT
            extra.extend(struct.pack(">I", self.context & 0xFFFFFFFF))
            if self.context >> 32:
                flags |= _WIDE
                extra.extend(struct.pack(">I", self.context >> 32))
        header = _BASE.pack(
            length & 65535,
            self.component,
            self.command,
            self.error,
            (self.message_type << 4) | self.user,
            (flags << 4) | (self.sequence >> 16),
            self.sequence & 65535,
        )
        return header + extra + self.payload
