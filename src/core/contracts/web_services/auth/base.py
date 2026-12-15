import core.contracts.web_services.base as lib
from core.contracts.web_services.auth.enums import (
    CommandName,
)

NAMESPACE = "http://gamespy.net/AuthService/"


class RequestBase(lib.RequestBase):
    version: int
    partner_code: int
    namespace_id: int
    game_id: int | None
    command_name: CommandName


class ResultBase(lib.ResultBase):
    response_code: int = 0


class LoginResultBase(ResultBase):
    response_code: int = 0
    length: int = 303
    """
    the length of certificate tag and its childen\n
    currently hard coded, no effect on anything
    """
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
