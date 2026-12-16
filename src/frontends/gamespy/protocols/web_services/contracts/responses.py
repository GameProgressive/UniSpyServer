from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.library.network.http_data import HttpData

from .results import SubmissionResult


class SubmissionResponse(ResponseBase):
    _result: SubmissionResult

    def build(self) -> None:
        body = self._result.body
        self.sending_buffer = HttpData(
            path=None,
            body=body,
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "Content-Length": len(body.encode()),
            },
        )
