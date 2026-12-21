import core.contracts.relay_requests as fnt
from backends.library.abstractions.contracts import DataResponse


class LeaseResponse(DataResponse):
    result: fnt.LeaseResult


class AuthorizeResponse(DataResponse):
    result: fnt.PathResult
