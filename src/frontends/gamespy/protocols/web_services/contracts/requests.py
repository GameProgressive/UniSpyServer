from pydantic import PrivateAttr

import core.contracts.web_services.requests as fnt
from frontends.gamespy.library.network.http_data import HttpData
from frontends.verification.certificate import authenticate

from ..abstractions.contracts import RequestBase


class SubmissionRequest(fnt.SubmissionRequest, RequestBase):
    _snapshot: object = PrivateAttr(default=None)
    _updates: dict[str, str] = PrivateAttr(default_factory=dict)

    @staticmethod
    def gs_parse(raw_request: HttpData) -> "SubmissionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        authenticate(data_dict["request_dict"])
        from uuid import uuid4

        fields = {}
        params = data_dict["request_dict"]
        data_dict.update(
            identity=params.get("identity"),
            certificate_present=params.get("certificate_present", False),
            request_dict={},
        )
        try:
            from uuid import UUID

            data_dict["game_id"] = int(params.pop("gameid"))
            if data.command_name == "CreateSession":
                data_dict.update(session_id=uuid4(), connection_id=uuid4())
            elif data.command_name != "ExecuteAdapter":
                data_dict["session_id"] = UUID(params["csid"])
                data_dict["connection_id"] = (
                    uuid4()
                    if data.command_name == "SetReportIntention"
                    else UUID(params["ccid"])
                )
            if data.command_name == "ExecuteAdapter":
                entries = params.pop("parameters")["FieldValue"]
                if isinstance(entries, dict):
                    entries = [entries]
                fields = {field["Name"]: field["Value"]["#text"] for field in entries}
                data_dict["adapter_table"] = params.pop("configid")
                action = params.pop("adapterName")
                if action == "ReadAndLock":
                    data_dict["adapter_owner_id"] = int(fields.pop("OwnerID"))
                    data_dict["adapter_action"] = "lock"
                elif action == "UpdateAndUnlock":
                    data_dict["adapter_record_id"] = int(fields.pop("recordid"))
                    data_dict["adapter_action"] = "update"
                data_dict["adapter_fields"] = {}
            if data.command_name in ("SubmitReport", "SubmitReportData"):
                declared = params.pop("authoritative", None)
                if declared is not None:
                    data_dict["authoritative"] = {
                        "1": True,
                        "true": True,
                        "0": False,
                        "false": False,
                    }[str(declared).lower()]
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
            data_dict["game_id"] = None
        data = SubmissionRequest(**data_dict)
        data._snapshot = params.get("snapshotData")
        data._updates = fields
        return data
