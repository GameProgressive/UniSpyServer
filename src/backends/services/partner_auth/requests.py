import backends.library.abstractions.contracts as lib
import core.contracts.partner_auth as fnt


class RequestBase(lib.RequestBase):
    data: fnt.ResolveRequest


class ResolveRequest(RequestBase):
    data: fnt.ResolveRequest
