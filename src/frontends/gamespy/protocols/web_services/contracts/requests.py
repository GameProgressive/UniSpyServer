import math

import core.contracts.web_services.requests as fnt
from core.contracts.web_services.sake.enums import SakeRecordType
from frontends.gamespy.library.network.http_data import HttpData
from frontends.verification.certificate import authenticate

from ..abstractions.contracts import RequestBase


def _candidates(text: str) -> dict[str, str | int | float]:
    # Adapter inputs omit the column type. Storage selects the matching typed value.
    values = {}
    for kind in SakeRecordType:
        try:
            if kind in (
                SakeRecordType.INT,
                SakeRecordType.INT64,
                SakeRecordType.SHORT,
                SakeRecordType.BYTE,
            ):
                values[kind.value] = int(text)
            elif kind == SakeRecordType.FLOAT:
                number = float(text)
                if math.isfinite(number):
                    values[kind.value] = number
            else:
                values[kind.value] = text
        except (ValueError, OverflowError):
            continue
    return values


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
                fields = {field["Name"]: field["Value"]["#text"] for field in entries}
                data_dict["adapter_table"] = params.pop("configid")
                action = params.pop("adapterName")
                data_dict["request_dict"] = {}
                if action == "ReadAndLock":
                    data_dict["adapter_owner_id"] = int(fields.pop("OwnerID"))
                    data_dict["adapter_action"] = "lock"
                elif action == "UpdateAndUnlock":
                    data_dict["adapter_record_id"] = int(fields.pop("recordid"))
                    data_dict["adapter_action"] = "update"
                data_dict["adapter_fields"] = {
                    name: _candidates(value) for name, value in fields.items()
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
