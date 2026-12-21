from typing import Literal

from .base import (
    ResultBase,
)


class GetPurchaseHistoryResult(ResultBase):
    code: int = 0


class GetStoreAvailabilityResult(ResultBase):
    code: int = 0
    availability: Literal["available", "maintenance", "retired", "not_launched"] = (
        "available"
    )
