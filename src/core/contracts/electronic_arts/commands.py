"""Structured EA REST. Only the socket adapter serializes client frames."""

from pydantic import BaseModel, Field

from core.contracts.gateway import GatewayResultBase

from .frames import Frame


class Command(BaseModel):
    operation: str
    frame: Frame | None = None


class Reply(GatewayResultBase):
    frames: list[Frame] = Field(default_factory=list, repr=False)
    notifications: dict[str, Frame] = Field(default_factory=dict, repr=False)

    values: dict | None = None
    sequence: int | None = None
    game: dict | None = None
    player: dict | None = None
    owner: str = ""
