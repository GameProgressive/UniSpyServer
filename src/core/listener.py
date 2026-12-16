"""Configuration-free types for standalone frontend connections."""

import logging
from uuid import UUID

from pydantic import BaseModel, Field


class ServerConfig(BaseModel):
    protocol: str = Field(default="gamespy", pattern=r"^[a-z][a-z0-9_]{0,31}$")
    server_id: UUID
    server_name: str
    listening_address: str
    listening_port: int  # Ensures listening_port is between 1 and 65535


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
        self.original_logger.warn(message)
