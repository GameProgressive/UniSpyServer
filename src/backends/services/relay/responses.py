import core.contracts.base as core
from backends.library.abstractions.contracts import DataResponse


class AllocationResult(core.ResultBase):
    address: tuple[int, str, int] | None


class AllocationResponse(DataResponse):
    result: AllocationResult
