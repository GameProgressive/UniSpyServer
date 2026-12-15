from pydantic import BaseModel

from core.contracts.websocket import WebsocketMessage as WsMessage


class ChannelMessage(BaseModel):
    target_name: str
    message: str


class WebsocketMessage(WsMessage):
    message: ChannelMessage
