import core.contracts.relay_requests as fnt
from backends.library.abstractions.contracts import DataResponse


class AuthorizeResponse(DataResponse):
    result: fnt.PathResult


class LeaseResponse(DataResponse):
    result: fnt.LeaseResult
