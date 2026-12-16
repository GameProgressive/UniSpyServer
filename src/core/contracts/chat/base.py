from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

import core.contracts.base as core
from core.contracts.chat.enums import CommandName


class IrcParam(BaseModel):
    prefix: str
    command: str
    params: list[str] = []
    trailing: str


class RequestBase(core.RequestBase):
    raw_request: str
    command_name: CommandName | None
    irc: IrcParam


class ResultBase(core.ResultBase):
    pass


SERVER_DOMAIN = "unispy.net"


class ChatChannelCaches(BaseModel):
    channel_name: str
    server_id: UUID
    creator: str
    game_name: str
    room_name: str
    topic: str | None
    password: str | None
    group_id: int
    max_num_user: int
    key_values: dict
    invited_nicks: list[str]
    modes: list[str]
    banned_nicks: list[str]
    update_time: datetime
