from core.contracts.gateway import Message


class Command(Message):
    name: str
    issued_token: str = ""
    language: str
    application_id: int
    auth_key: str | None = None
