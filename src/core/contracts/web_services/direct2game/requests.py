from core.contracts.web_services.base import RequestBase
from core.contracts.web_services.direct2game.base import (
    RequestBase,
)


class GetPurchaseHistoryRequest(RequestBase):
    game_id: int
    access_token: str
    proof: str
    certificate: str


class GetStoreAvailabilityRequest(RequestBase):
    game_id: int
    version: int
    region: str
    access_token: str
