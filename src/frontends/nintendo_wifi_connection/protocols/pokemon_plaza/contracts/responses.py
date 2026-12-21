from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class PokemonPlazaResponse(ResponseBase):
    _result: results.PokemonPlazaResult

    def __init__(self, result: results.PokemonPlazaResult) -> None:
        assert isinstance(result, results.PokemonPlazaResult)
        super().__init__(result)

    def build(self) -> None:
        r = self._result
        if r.notice is not None:
            r.body = (
                f"error: {r.notice:<15}" if r.wrapper_error else r.notice
            ).encode()
            r.headers["Content-Type"] = "text/plain; charset=utf-8"
        elif not r.headers and r.status == 200:
            r.headers["Content-Type"] = "application/octet-stream"
        if r.acknowledged or r.state_data is not None:
            r.body = bytes(4) + (b"thx\0" if r.acknowledged else r.state_data)
            r.headers["Content-Type"] = "application/octet-stream"
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
