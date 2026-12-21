from pydantic import BaseModel

from core.contracts.electronic_arts.frames import Frame
from frontends.library.transport.commands import RequestBase as Parser
from frontends.library.transport.commands import ResponseBase as Builder

from ..aggregates.enums import Listener
from ..aggregates.exceptions import ProtocolError


class RequestBase(Parser, BaseModel):
    frame: Frame | None = None

    @staticmethod
    def listener(name: str):
        try:
            return Listener(name)
        except ValueError as exc:
            raise ProtocolError("Unknown fesl listener") from exc


class ResponseBase(Builder):
    """Build fesl replies using the shared validated result type."""
