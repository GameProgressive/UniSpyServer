from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class TonyHawkResponse(ResponseBase):
    _result: results.TonyHawkResult

    def __init__(self, result: results.TonyHawkResult) -> None:
        assert isinstance(result, results.TonyHawkResult)
        super().__init__(result)

    def build(self) -> None:
        if self._result.motd:
            self._result.headers["X-UniSpy-Motd"] = "1"
        if self._result.vault_file:
            self._result.headers["X-UniSpy-Vault"] = "1"
        if self._result.uploaded:
            self._result.body = b"OK\r\n"
        if self._result.lines is not None:
            import base64

            from core.contracts.tony_hawk import MAX_LIST

            output = bytearray()
            for value in self._result.lines:
                try:
                    line = base64.b64decode(value, validate=True)
                except ValueError:
                    self.sending_buffer = Response(status=503)
                    return
                if len(output) + len(line) > MAX_LIST:
                    break
                output.extend(line)
            self._result.body = bytes(output)
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
