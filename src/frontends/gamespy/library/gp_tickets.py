"""GameSpy login ticket representation on the player device."""

import secrets


def issue() -> str:
    return secrets.token_urlsafe(16) + "__"


def is_ticket(value: str) -> bool:
    return len(value) == 24 and value.endswith("__")


def ticket_or_empty(value: str) -> str:
    return value if is_ticket(value) else ""
