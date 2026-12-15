import core.contracts.web_services.base as lib
from core.contracts.web_services.direct2game.aggregation.enums import (
    CommandName,
)

NAMESPACE = "http://gamespy.net/commerce/"


class RequestBase(lib.RequestBase):
    command_name: CommandName
    pass


class ResultBase(lib.ResultBase):
    pass
