from uuid import UUID

from pydantic import BaseModel

from frontends.gamespy.library.network.websocket_brocker import (
    WebsocketMessage as WsMessage,
)

from ..contracts.requests import ClientMessageRequest


class WebsocketMessage(WsMessage):
    message: ClientMessageRequest
