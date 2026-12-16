import core.contracts.base as core
from core.contracts.server_browser.v1.enums import CommandName


class RequestBase(core.RequestBase):
    request_dict: dict[str, str]
    raw_request: str
    command_name: CommandName


class ResultBase(core.ResultBase):
    pass
