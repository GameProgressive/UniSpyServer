from frontends.gamespy.library.abstractions.contracts import ResultBase, ResponseBase
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.abstractions.handler import CmdHandlerBase


class SubmissionResult(ResultBase):
    body: str


class SubmissionResponse(ResponseBase):
    def build(self) -> None:
        if not isinstance(self._result, SubmissionResult):
            raise TypeError("SubmissionResponse requires a SubmissionResult")
        body = self._result.body
        self.sending_buffer = HttpData(
            path=None,
            body=body,
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "Content-Length": len(body.encode()),
            },
        )


class SubmissionHandler(CmdHandlerBase):
    def _get_property_types(self) -> None:
        self._result_cls = SubmissionResult
        self._response_cls = SubmissionResponse
