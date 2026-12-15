from uuid import UUID

from pydantic import BaseModel, TypeAdapter

from core.contracts.chat.results import KickResult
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


chat_event = TypeAdapter(WebsocketMessage | KickNotification)
