from ....abstractions.handler import CmdHandlerBase
from ..contracts.responses import StatisticsResponse
from ..contracts.results import StatisticsResult


class StatisticsHandler(CmdHandlerBase):
    _result: StatisticsResult
    _response: StatisticsResponse
