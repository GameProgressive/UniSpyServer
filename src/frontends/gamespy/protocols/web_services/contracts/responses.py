import xmltodict

from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.library.network.http_data import HttpData

from .results import SubmissionResult


class SubmissionResponse(ResponseBase):
    _result: SubmissionResult

    def __init__(self, result: SubmissionResult) -> None:
        assert isinstance(result, SubmissionResult)
        super().__init__(result)

    def build(self) -> None:
        action = self._result.action
        content = {action + "Response": self._result.body}
        if self._result.competition:
            content = {
                "soap:Envelope": {
                    "@xmlns:soap": "http://schemas.xmlsoap.org/soap/envelope/",
                    "soap:Body": {
                        action + "Response": {
                            "@xmlns": "http://gamespy.net/competition/",
                            action + "Result": self._result.body,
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
