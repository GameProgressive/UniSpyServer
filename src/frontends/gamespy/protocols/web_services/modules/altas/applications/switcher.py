from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.abstractions.contracts import RequestBase
from frontends.gamespy.protocols.web_services.abstractions.handler import CmdHandlerBase
from frontends.gamespy.protocols.web_services.applications import switcher as web
from frontends.gamespy.protocols.web_services.applications.submission import (
    SubmissionHandler,
)

from .statistics import StatisticsHandler, parse_query


class Switcher(web.Switcher):
    def _create_cmd_handlers(
        self, name: str, raw_request: HttpData
    ) -> CmdHandlerBase | None:
        if name in ("GetPlayerStats", "GetGameStats", "GetTeamStats"):
            return StatisticsHandler(self._client, parse_query(raw_request))
        if name in ("CreateSession", "SetReportIntention", "SubmitReportData"):
            return SubmissionHandler(self._client, RequestBase.gs_parse(raw_request))
        return None
