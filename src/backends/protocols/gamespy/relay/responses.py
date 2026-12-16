import core.contracts.gamespy.relay.requests as fnt
from backends.library.abstractions.contracts import DataResponse


class AuthorizeResponse(DataResponse):
    result: fnt.PathResult
