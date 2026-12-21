import xmltodict

from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.library.network.http_data import HttpData

from .results import SubmissionResult

_ADAPTER_RESULTS = {
    "denied": "NoPermission",
    "missing": "RecordNotFound",
    "locked": "RecordLocked",
    "unknown_field": "FieldNotFound",
    "ok": "Success",
}


class SubmissionResponse(ResponseBase):
    _result: SubmissionResult

    def __init__(self, result: SubmissionResult) -> None:
        assert isinstance(result, SubmissionResult)
        super().__init__(result)

    def build(self) -> None:
        action = self._result.action
        payload = self._result.body
        if action == "ExecuteAdapter":
            values = payload.get("values")
            if isinstance(values, dict) and "record_id" in payload:
                values = {**values, "recordid": payload["record_id"]}
            payload = {"ExecuteAdapterResult": _ADAPTER_RESULTS[payload["outcome"]]}
            if isinstance(values, dict) and values:
                columns = [
                    {"Name": name, "Value": str(value)}
                    for name, value in values.items()
                ]
                payload["Records"] = {"Record": {"Columns": {"anyType": columns}}}
        else:
            outcome = payload["outcome"]
            payload = {
                "result": int(outcome != "ok"),
                **{
                    wire: payload[key]
                    for key, wire in (("session_id", "csid"), ("connection_id", "ccid"))
                    if key in payload
                },
            }
            if outcome != "ok":
                payload["message"] = (
                    "Unknown session"
                    if outcome == "unknown_session"
                    else "Invalid request or session"
                )
        content = {action + "Response": payload}
        if self._result.competition:
            content = {
                "soap:Envelope": {
                    "@xmlns:soap": "http://schemas.xmlsoap.org/soap/envelope/",
                    "soap:Body": {
                        action + "Response": {
                            "@xmlns": "http://gamespy.net/competition/",
                            action + "Result": payload,
                        }
                    },
                }
            }
        body = xmltodict.unparse(content)
        self.sending_buffer = HttpData(
            path=None,
            body=body,
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "Content-Length": len(body.encode()),
            },
        )
