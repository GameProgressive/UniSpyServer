import core.contracts.base as core
from core.contracts.query_report.v1.enums import CommandName


class RequestBase(core.RequestBase):
    raw_request: CommandName
    request_dict: dict[str, str]


class ResultBase(core.ResultBase):
    pass
