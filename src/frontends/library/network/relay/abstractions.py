"""Transport-independent endpoint contracts."""

from typing import Protocol


class Participant(Protocol):
    def on_disconnected(self) -> None: ...


class Expiring(Protocol):
    @property
    def expires(self) -> float: ...
