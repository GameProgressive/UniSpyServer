import backends.library.abstractions.contracts as lib
import core.contracts.server_browser.v2.requests as fnt


class RequestBase(lib.RequestBase):
    data: fnt.RequestBase


class ServerListRequest(RequestBase):
    data: fnt.ServerListRequest


class AdHocRequestBase(RequestBase):
    data: fnt.AdHocRequestBase


class ClientMessageRequest(AdHocRequestBase):
    data: fnt.ClientMessageRequest


class ServerInfoRequest(AdHocRequestBase):
    data: fnt.ServerInfoRequest
