from core.contracts.chat.base import (
    RequestBase,
    ResultBase,
)
from core.contracts.chat.enums import MessageType


class ChannelRequestBase(RequestBase):
    channel_name: str


class ChannelMessageRequestBase(ChannelRequestBase):
    type: MessageType
    message: str
    target_name: str


class ChannelMessageResultBase(ResultBase):
    sender_nick_name: str
    sender_user_name: str
    target_name: str
    message: str
