from ..abstractions.handler import CmdHandlerBase
from ..contracts.requests import StatisticsRequest
from ..contracts.responses import StatisticsResponse
from ..contracts.results import StatisticsResult


class StatisticsHandler(CmdHandlerBase):
    _request: StatisticsRequest
    _result: StatisticsResult
    _response: StatisticsResponse

    def _prepare_data(self):
        from uuid import uuid4

        super()._prepare_data()
        data = self._temp_data["data"]
        data["new_session_id"] = str(uuid4())
        data["new_connection_id"] = str(uuid4())
