import core.contracts.base as core

from .enums import CommandName


class RequestBase(core.RequestBase):
    raw_request: str
    command_name: CommandName
    request_dict: dict[str, str]


class ResultBase(core.ResultBase):
    pass
