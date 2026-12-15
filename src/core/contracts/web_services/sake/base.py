from pydantic import Field

import core.contracts.web_services.base as lib
from core.contracts.web_services.sake.enums import (
    CommandName,
    SakePlatform,
)

NAMESPACE = "http://gamespy.net/sake"


class RequestBase(lib.RequestBase):
    command_name: CommandName
    game_id: int = Field(ge=0, le=2147483647)
    table_id: str = Field(min_length=1, max_length=255)
    secret_key: str | None
    login_ticket: str
    platform: SakePlatform
    """
    c sdk require gp to get login_ticket
    dotnet sdk require auth service to get session token
    """


class ResultBase(lib.ResultBase):
    login_ticket: str
    command_name: CommandName
    """
    CreateRecordResponse,
    UpdateRecordResponse,
    ....
    """
    pass
