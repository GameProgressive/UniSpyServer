import time

from pydantic import BaseModel, Field, PositiveInt, field_validator


class ClanNotice(BaseModel):
    sender: PositiveInt
    namespace: int
    recipients: list[PositiveInt] = Field(min_length=1, max_length=256)
    message: str = Field(max_length=4128)
    timestamp: int = Field(default_factory=lambda: int(time.time()))

    @field_validator("message")
    @classmethod
    def safe(cls, value: str) -> str:
        if not value.isascii() or "\\" in value or "\0" in value:
            raise ValueError("Invalid GP message")
        return value
