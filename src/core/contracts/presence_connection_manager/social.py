from core.contracts.presence_connection_manager.base import RequestBase, ResultBase


class SocialCommand(RequestBase):
    ticket: str
    actor: int
    profile: int
    password_hash: str | None = None


class SocialResult(ResultBase):
    recipients: list[int] = []
    kind: int = 0
    message: str = ""
    status: dict[str, str] = {}
    error: int = 0
