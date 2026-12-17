from core.contracts.gateway import Message


class Letter(Message):
    ident: int
    valid: bool = False
    body: bytes = b""
    recipients: list[str] = []
    metadata: dict[str, str] = {}


class MailRequest(Message):
    fields: dict[str, str] | None = None
    messages: list[Letter] = []
