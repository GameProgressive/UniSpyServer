from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class WiiConnect24Handler(CmdHandlerBase):
    _request: requests.WiiConnect24Request
    _response: responses.WiiConnect24Response
    _result: results.WiiConnect24Result

    def _response_construct(self):
        from ..contracts.mail import check_reply

        if self._result.mail_check is not None:
            self._result.body = check_reply(
                self._result.mail_check, (self._request.fields or {})["chlng"]
            )
        super()._response_construct()
