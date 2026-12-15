from core.contracts.gateway import Message


class Command(Message):
    name: str
    signature: str
    language: str
    application_id: int
    auth_key: str | None = None
