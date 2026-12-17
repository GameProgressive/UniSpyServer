from pydantic import Field

from .base import ResultBase
from .enums import GPStatusCode
from .requests import SocialRequest


class SocialCommand(SocialRequest):
    ticket: str
    actor: int
    profile: int


class SocialResult(ResultBase):
    recipients: list[int] = Field(default_factory=list)
    kind: int = 0
    message: str = ""
    status: dict[str, str] = Field(default_factory=dict)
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


class BuddyEvent(SocialNotificationResult):
    signature: str | None = None
    state: GPStatusCode | None = None
    location: str = ""
    namespace: int
    recipients: list[int]


class BuddyEventsResult(ResultBase):
    events: list[BuddyEvent] = Field(default_factory=list)
    error: int = 0
