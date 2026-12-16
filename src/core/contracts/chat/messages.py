from uuid import UUID

from pydantic import BaseModel, Field, TypeAdapter

from core.contracts.websocket import WebsocketMessage as WsMessage

from .results import KickResult, PrivateResult


class ChannelMessage(BaseModel):
    target_name: str
    message: str
    exclude_endpoint: str | None = None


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


class KillNotification(WsMessage):
    message: str
    nick: str
    recipient_server: UUID
    recipient_endpoint: str


chat_event = TypeAdapter(
    KillNotification | PrivateNotification | KickNotification | WebsocketMessage
)
