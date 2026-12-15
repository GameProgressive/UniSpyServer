import core.contracts.base as lib
from core.contracts.server_browser.v1.enums import CommandName


class RequestBase(lib.RequestBase):
    request_dict: dict[str, str]
    raw_request: str
    command_name: CommandName


class ResultBase(lib.ResultBase):
    pass
