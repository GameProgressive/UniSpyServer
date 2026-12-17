import backends.library.abstractions.contracts as lib
import core.contracts.nat_negotiation.requests as fnt


class RequestBase(lib.RequestBase):
    data: fnt.RequestBase


class ConnectRequest(RequestBase):
    """
    Server will send this request to client to let them connect to each other
    """

    data: fnt.ConnectRequest


class InitRequest(RequestBase):
    data: fnt.InitRequest


class ReportRequest(RequestBase):
    data: fnt.ReportRequest


class AddressCheckRequest(RequestBase):
    data: fnt.AddressCheckRequest


class ErtAckRequest(RequestBase):
    data: fnt.ErtAckRequest
