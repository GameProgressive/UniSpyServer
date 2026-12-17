from frontends.library.transport.commands import RequestBase as Parser
from frontends.library.transport.commands import ResponseBase as Builder

from ..aggregates.enums import Listener
from ..aggregates.exceptions import ProtocolError


class RequestBase(Parser):
    @staticmethod
    def parse_listener(name: str):
        try:
            return Listener(name)
        except ValueError as exc:
            raise ProtocolError("Unknown direct2game listener") from exc


class ResponseBase(Builder):
    """Build direct2game replies using the shared validated result type."""
