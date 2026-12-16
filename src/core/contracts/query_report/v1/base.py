import core.contracts.base as core

from .enums import CommandName


class RequestBase(core.RequestBase):
    raw_request: CommandName
    request_dict: dict[str, str]


class ResultBase(core.ResultBase):
    pass
