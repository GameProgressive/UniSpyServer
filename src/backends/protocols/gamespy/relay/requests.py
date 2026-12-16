import backends.library.abstractions.contracts as lib
import core.contracts.gamespy.relay.requests as fnt


class RequestBase(lib.RequestBase):
    data: fnt.PathRequest


class AuthorizeRequest(RequestBase):
    data: fnt.PathRequest
