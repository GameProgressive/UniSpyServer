import backends.library.abstractions.contracts as lib

import core.contracts.relay_requests as fnt_relay


class LeaseRequest(lib.RequestBase):
    data: fnt_relay.LeaseCommand


class AuthorizeRequest(lib.RequestBase):
    data: fnt_relay.PathRequest
