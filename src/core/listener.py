"""Configuration-free types for standalone frontend connections."""

import logging
from uuid import UUID

from pydantic import BaseModel, Field


class ServerConfig(BaseModel):
    protocol: str = Field(default="gamespy", pattern=r"^[a-z][a-z0-9_]{0,31}$")
    server_id: UUID
    server_name: str
    listening_address: str
    listening_port: int = Field(ge=0, le=65535)


ENDPOINT_WIDTH = len("[255.255.255.255:65535]")
EVENT_WIDTH = len("[disconnect]")


def format_event(event: str | None, content: object = None, *, prefix: str = "") -> str:
    # Plain client messages reserve the same column as tagged events.
    label = f"[{event}]" if event is not None else ""
    if content is not None:
        label = f"{label:<{EVENT_WIDTH}}: {content}"
    if not prefix:
        return label
    return f"{prefix:<{ENDPOINT_WIDTH}} {label}"


class LogWriter:
    original_logger: logging.Logger

    def __init__(self, logger) -> None:
        self.original_logger = logger

    def debug(self, message: str):
        self.original_logger.debug(message)

    def info(self, message: str):
        self.original_logger.info(message)

    def error(self, message: str):
        self.original_logger.error(message)

    def warn(self, message: str):
        self.original_logger.warning(message)
