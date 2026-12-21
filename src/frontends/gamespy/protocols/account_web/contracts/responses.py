from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class AccountWebResponse(ResponseBase):
    _result: results.AccountWebResult

    def __init__(self, result: results.AccountWebResult) -> None:
        assert isinstance(result, results.AccountWebResult)
        super().__init__(result)

    def build(self) -> None:
        if self._result.use_default:
            self._result.headers["x-use-default"] = "1"
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
