from .. import base as lib
from .enums import (
    CommandName,
)

NAMESPACE = "http://gamespy.net/AuthService/"


class RequestBase(lib.RequestBase):
    issued_token: str = ""
    version: int
    partner_code: int
    namespace_id: int
    game_id: int | None
    command_name: CommandName


class ResultBase(lib.ResultBase):
    outcome: str = "ok"


class LoginResultBase(ResultBase):
    user_id: int
    profile_id: int
    profile_nick: str
    unique_nick: str
    version: int
    namespace_id: int
    partner_code: int
    cdkey_hash: str | None = None
    session_token: str
    command_name: CommandName
    """
    c# version data, equal to pcm login_ticket
    """
