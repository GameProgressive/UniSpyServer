from .. import base as lib
from .aggregation.enums import (
    CommandName,
)

NAMESPACE = "http://gamespy.net/commerce/"


class RequestBase(lib.RequestBase):
    command_name: CommandName
    pass


class ResultBase(lib.ResultBase):
    command_name: CommandName
