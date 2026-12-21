import core.contracts.web_services.requests as fnt
from frontends.gamespy.library.network.http_data import HttpData
from frontends.verification.certificate import authenticate

from ..abstractions.contracts import RequestBase


class SubmissionRequest(fnt.SubmissionRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "SubmissionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        authenticate(data_dict["request_dict"])
        from uuid import uuid4

        params = data_dict["request_dict"]
        if data.command_name == "CreateSession":
            data_dict["new_session_id"] = str(uuid4())
        if data.command_name in ("CreateSession", "SetReportIntention"):
            data_dict["new_connection_id"] = str(uuid4())
        try:
            data_dict["game_id"] = int(params.pop("gameid"))
            if data.command_name == "ExecuteAdapter":
                entries = params.pop("parameters")["FieldValue"]
                if isinstance(entries, dict):
                    entries = [entries]
                data_dict["adapter_fields"] = {
                    field["Name"]: field["Value"]["#text"] for field in entries
                }
            if data.command_name in ("SubmitReport", "SubmitReportData"):
                declared = params.pop("authoritative", None)
                if declared is not None:
                    data_dict["authoritative"] = {
                        "1": True,
                        "true": True,
                        "0": False,
                        "false": False,
                    }[str(declared).lower()]
        except (ValueError, KeyError, TypeError, OverflowError):
            data_dict["game_id"] = None
        data = SubmissionRequest(**data_dict)
        return data
