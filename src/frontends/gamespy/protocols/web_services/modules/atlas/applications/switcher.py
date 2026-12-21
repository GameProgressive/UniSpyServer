from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.applications import switcher as web
from frontends.gamespy.protocols.web_services.applications.handlers import (
    SubmissionHandler,
)
from frontends.gamespy.protocols.web_services.contracts.requests import (
    SubmissionRequest,
)

from ..abstractions.handler import (
    CmdHandlerBase,
)
from ..contracts.requests import StatisticsRequest
from .handlers import StatisticsHandler


class Switcher(web.Switcher):
    attachment: bytes | None = None

    def _create_cmd_handlers(
        self, name: str, raw_request: HttpData
    ) -> CmdHandlerBase | None:
        if self.attachment is not None and name != "SubmitReport":
            raise ValueError("Unexpected DIME action")
        if name in ("GetPlayerStats", "GetGameStats", "GetTeamStats"):
            return StatisticsHandler(
                self._client, StatisticsRequest.gs_parse(raw_request)
            )
        if name in (
            "CreateSession",
            "SetReportIntention",
            "SubmitReportData",
            "SubmitReport",
        ):
            request = SubmissionRequest.gs_parse(raw_request)
            if name in ("SubmitReportData", "SubmitReport"):
                from hashlib import sha256
                from uuid import UUID

                from core.contracts.web_services.altas.report import (
                    MAX_REPORT,
                    report_model,
                )
                from ..report import validate_snapshot

                params = request.request_dict
                encoded = params.pop("snapshotData", None)
                # Never accept client-supplied internal fields.
                params.pop("report", None)
                params.pop("snapshotDigest", None)
                try:
                    if name == "SubmitReport":
                        if self.attachment is None or encoded is not None:
                            raise ValueError
                        payload = self.attachment
                    else:
                        if (
                            not isinstance(encoded, str)
                            or len(encoded) > 2 * MAX_REPORT
                        ):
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
