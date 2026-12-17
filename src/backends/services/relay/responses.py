from backends.library.abstractions.contracts import DataResponse
from core.contracts.relay import AllocationResult as AllocationResult


class AllocationResponse(DataResponse):
    result: AllocationResult
