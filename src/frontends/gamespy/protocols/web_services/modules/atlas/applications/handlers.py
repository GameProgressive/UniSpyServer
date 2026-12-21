from ..abstractions.handler import CmdHandlerBase
from ..contracts.requests import StatisticsRequest
from ..contracts.responses import StatisticsResponse
from ..contracts.results import StatisticsResult


class StatisticsHandler(CmdHandlerBase):
    _request: StatisticsRequest
    _result: StatisticsResult
    _response: StatisticsResponse
