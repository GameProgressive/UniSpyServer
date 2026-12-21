"""Incremental stream framing. One decoder per connection."""

from collections.abc import Iterator


class FrameBuffer:
    def __init__(self, delimiter: bytes | None = None, *, limit: int = 1024 * 1024):
        # None selects a two-byte network-order length including the header.
        if delimiter == b"" or limit < 1:
            raise ValueError("Invalid frame configuration")
        self.delimiter = delimiter
        self.limit = limit
        self.pending = bytearray()

    def feed(self, chunk: bytes) -> Iterator[bytes]:
        start = len(self.pending)
        self.pending.extend(chunk)
        while self.pending:
            if self.delimiter is None:
                if len(self.pending) < 2:
                    return
                size = int.from_bytes(self.pending[:2], "big")
                if size < 4:
                    raise ValueError("Invalid packet length")
            else:
                offset = max(0, start - len(self.delimiter) + 1)
                index = self.pending.find(self.delimiter, offset)
                if index < 0:
                    if len(self.pending) >= self.limit:
                        raise ValueError("Unterminated frame")
                    return
                size = index + len(self.delimiter)
            if size > self.limit:
                raise ValueError("Frame too large")
            if size > len(self.pending):
                return
            frame = bytes(self.pending[:size])
            del self.pending[:size]
            start = 0
            yield frame
