from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.applications import switcher as web
from frontends.gamespy.protocols.web_services.applications.handlers import (
    SubmissionHandler,
)
from frontends.gamespy.protocols.web_services.contracts.requests import (
    SubmissionRequest,
)
from frontends.gamespy.protocols.web_services.modules.atlas.abstractions.handler import (
    CmdHandlerBase,
)

from ..contracts.requests import parse_query
from .handlers import StatisticsHandler


class Switcher(web.Switcher):
    def _create_cmd_handlers(
        self, name: str, raw_request: HttpData
    ) -> CmdHandlerBase | None:
        if name in ("GetPlayerStats", "GetGameStats", "GetTeamStats"):
            return StatisticsHandler(self._client, parse_query(raw_request))
        if name in ("CreateSession", "SetReportIntention", "SubmitReportData"):
            request = SubmissionRequest.gs_parse(raw_request)
            if name == "SubmitReportData":
                from hashlib import sha256
                from uuid import UUID

                from core.contracts.web_services.altas.report import (
                    MAX_REPORT,
                    report_model,
                    validate_snapshot,
                )

                params = request.request_dict
                encoded = params.pop("snapshotData", None)
                # Never accept client-supplied internal fields.
                params.pop("report", None)
                params.pop("snapshotDigest", None)
                try:
                    if not isinstance(encoded, str) or len(encoded) > 2 * MAX_REPORT:
                        raise ValueError
                    payload = bytes.fromhex(encoded)
                    report = validate_snapshot(payload, UUID(str(params["ccid"])))
                    params["report"] = report_model.dump_python(report, mode="json")
                    params["snapshotDigest"] = sha256(payload).hexdigest()
                except (ValueError, KeyError, TypeError):
                    pass  # Keep the normal invalid-submission response.
            request.raw_request = request.raw_request.model_copy(update={"body": ""})
            return SubmissionHandler(self._client, request)
        return None
