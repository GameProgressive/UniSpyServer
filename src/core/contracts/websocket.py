from typing import Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel

Payload = TypeVar("Payload", bound=str)


class WebsocketMessage(BaseModel, Generic[Payload]):
    """
    The websocket message from backends
    """

    sender_server_id: UUID
    message: Payload
