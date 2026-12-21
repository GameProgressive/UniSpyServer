from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class PTResponse(ResponseBase):
    _result: results.PTResult

    def __init__(self, result: results.PTResult) -> None:
        assert isinstance(result, results.PTResult)
        super().__init__(result)

    def build(self) -> None:
        from .wire import _TEXT, download_response, render

        if self._result.action == "download":
            self.sending_buffer = download_response(self._result.download)
        elif self._result.action == "usage":
            self.sending_buffer = Response(headers=_TEXT)
        else:
            self.sending_buffer = render(self._result)
