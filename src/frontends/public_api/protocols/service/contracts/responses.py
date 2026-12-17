from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class CatalogResponse(ResponseBase):
    _result: results.CatalogResult

    def __init__(self, result: results.CatalogResult) -> None:
        assert isinstance(result, results.CatalogResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
