from typing import Literal

from core.contracts.gateway import Message


class Command(Message):
    operation: Literal["page", "login", "logout", "ticker"] = "page"
    name: str
    issued_token: str = ""
    language: str
    application_id: int
    auth_key: str | None = None
