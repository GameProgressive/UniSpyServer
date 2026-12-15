import core.contracts.base as lib
from core.contracts.query_report.v1.enums import CommandName


class RequestBase(lib.RequestBase):
    raw_request: CommandName
    request_dict: dict[str, str]


class ResultBase(lib.ResultBase):
    pass
