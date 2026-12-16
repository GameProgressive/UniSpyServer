from dataclasses import dataclass


@dataclass(frozen=True)
class RelayResult:
    payload: bytes
