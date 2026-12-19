import core.contracts.relay_requests as fnt
from backends.library.abstractions.contracts import DataResponse
from core.contracts.relay import AllocationResult as AllocationResult


class AllocationResponse(DataResponse):
    result: AllocationResult


class LeaseResponse(DataResponse):
    result: fnt.LeaseResult


class AuthorizeResponse(DataResponse):
    result: fnt.PathResult
