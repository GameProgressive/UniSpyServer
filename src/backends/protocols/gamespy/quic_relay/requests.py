import backends.library.abstractions.contracts as lib
import core.contracts.relay_requests as fnt


class RequestBase(lib.RequestBase):
    data: fnt.PathRequest | fnt.LeaseCommand


class AuthorizeRequest(RequestBase):
    data: fnt.PathRequest


class LeaseRequest(RequestBase):
    data: fnt.LeaseCommand
