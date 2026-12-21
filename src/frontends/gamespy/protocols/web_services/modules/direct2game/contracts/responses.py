from frontends.gamespy.protocols.direct2game.contracts.presentation import STORE_CODES
from frontends.gamespy.protocols.web_services.aggregates.soap_envelop import (
    SoapEnvelop,
)

from ..abstractions.contracts import (
    ResponseBase,
)
from .results import (
    GetPurchaseHistoryResult,
    GetStoreAvailabilityResult,
)


class GetPurchaseHistoryResponse(ResponseBase):
    _result: GetPurchaseHistoryResult

    def __init__(self, result: GetPurchaseHistoryResult) -> None:
        assert isinstance(result, GetPurchaseHistoryResult)
        super().__init__(result)

    def build(self) -> None:
        self._content = SoapEnvelop("GetPurchaseHistoryResult")
        self._content.add("status")
        self._content.add("code", self._result.code)
        self._content.go_to_content_element()
        self._content.add("orderpurchases")
        self._content.add("count", 0)
        super().build()


class GetStoreAvailabilityResponse(ResponseBase):
    _result: GetStoreAvailabilityResult

    def __init__(self, result: GetStoreAvailabilityResult) -> None:
        assert isinstance(result, GetStoreAvailabilityResult)
        super().__init__(result)

    def build(self) -> None:
        self._content = SoapEnvelop("GetStoreAvailabilityResult")
        self._content.add("status")
        self._content.add("code", self._result.code)
        self._content.go_to_content_element()
        self._content.add("storestatusid", STORE_CODES[self._result.availability])
        super().build()
