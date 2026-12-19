"""Public session fields returned by the relay control API."""

from typing import TypedDict


class SessionRecord(TypedDict):
    session_id: str
    kind: str
    protocol: str
    label: str | None
    node_id: str
    region: str
    relay_addr: str
    relay_key: int
    participant_count: int
    max_participants: int
    participants: list[str]
    initial_participants: list[str]
    expires_in_secs: int
