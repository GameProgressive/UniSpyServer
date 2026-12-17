"""Structured EA REST. Only the socket adapter serializes client frames."""

from collections.abc import Mapping

from pydantic import BaseModel, Field

from core.contracts.gateway import GatewayResultBase

from .frames import Frame


class Command(BaseModel):
    operation: str
    frame: Frame | None = None


class Reply(GatewayResultBase):
    frames: list[Frame] = Field(default_factory=list, repr=False)
    notifications: dict[str, Frame] = Field(default_factory=dict, repr=False)


def message(kind: str, identifier: int, fields: Mapping[str, object]) -> Frame:
    return Frame(
        kind=kind, identifier=identifier, fields={k: str(v) for k, v in fields.items()}
    )
