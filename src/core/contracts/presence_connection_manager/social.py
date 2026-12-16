from .base import ResultBase
from .requests import SocialRequest


class SocialCommand(SocialRequest):
    ticket: str
    actor: int
    profile: int


class SocialResult(ResultBase):
    recipients: list[int] = []
    kind: int = 0
    message: str = ""
    status: dict[str, str] = {}
    error: int = 0
    quiet_flags: int = 0


class SocialNotificationResult(ResultBase):
    sender_id: int
    timestamp: int
    kind: int
    message: str
    status: dict[str, str]


class DeleteProfileResult(ResultBase):
    reply_id: str
