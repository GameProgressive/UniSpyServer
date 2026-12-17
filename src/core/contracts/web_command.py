"""Internal web operations. Pairs preserve duplicate fields and ordering."""

from pydantic import Field

from .gateway import Message


class WebCommand(Message):
    pairs: list[tuple[str, str]] | None = Field(default_factory=list)
    claim: dict | None = None
    players: list[bytes | None] = Field(default_factory=list)
    pid: int | None = None

    def parameters(self) -> list[tuple[str, str]]:
        if self.pairs is None:
            raise ValueError("Malformed form")
        return self.pairs
