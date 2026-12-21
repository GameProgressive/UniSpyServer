from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class MKWRaceHandler(CmdHandlerBase):
    _request: requests.MKWRaceRequest
    _response: responses.MKWRaceResponse
    _result: results.MKWRaceResult

    def _data_operate(self):
        if self._request.malformed:
            self._result = results.MKWRaceResult(
                status=400,
                body=b"missing or unsupported SOAPAction"
                if self._request.command_name
                else b"invalid soap body",
            )
            return
        super()._data_operate()
