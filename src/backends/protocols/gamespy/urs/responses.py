from backends.library.abstractions.contracts import DataResponse
from core.contracts.base import ResultBase


class AllocationResult(ResultBase):
    address: tuple[int, str, int] | None


class AllocationResponse(DataResponse):
    result: AllocationResult
