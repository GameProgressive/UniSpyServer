from uuid import UUID

from pydantic import BaseModel, Field, TypeAdapter

from core.contracts.chat.results import KickResult, PrivateResult
from core.contracts.websocket import WebsocketMessage as WsMessage


class ChannelMessage(BaseModel):
    target_name: str
    message: str


class WebsocketMessage(WsMessage):
    message: ChannelMessage


class KickNotification(WsMessage):
    """Only the backend can publish membership changes after committing them."""

    message: KickResult
    recipient_servers: list[UUID]


class PrivateNotification(WsMessage):
    """A private message is addressed to one registered TCP connection."""

    message: PrivateResult = Field(repr=False)
    recipient_server: UUID
    recipient_endpoint: str = Field(repr=False)


chat_event = TypeAdapter(PrivateNotification | KickNotification | WebsocketMessage)
