from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class DLS1Response(ResponseBase):
    _result: results.DLS1Result

    def __init__(self, result: results.DLS1Result) -> None:
        assert isinstance(result, results.DLS1Result)
        super().__init__(result)

    def build(self) -> None:
        from core.contracts.nintendo_wifi_connection.http import MAX_REPLY

        r = self._result
        if r.count is not None:
            r.body = str(r.count).encode()
        if r.rows is not None:
            body = (
                "\r\n".join(
                    "\t".join(
                        (row.filename, row.description, *row.attributes, str(row.size))
                    )
                    for row in r.rows
                )
                + "\r\n"
            ).encode()
            if len(body) > MAX_REPLY:
                r.status = 413
            else:
                r.body = body
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
