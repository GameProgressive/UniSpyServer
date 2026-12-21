from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class NASResponse(ResponseBase):
    _result: results.NASResult

    def __init__(self, result: results.NASResult) -> None:
        assert isinstance(result, results.NASResult)
        super().__init__(result)

    def build(self) -> None:
        from frontends.nintendo_wifi_connection.library.form import encode_dwc_form

        if self._result.fields is not None:
            self._result.body = encode_dwc_form(self._result.fields)
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
