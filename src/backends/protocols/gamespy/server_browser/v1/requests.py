import backends.library.abstractions.contracts as lib
import core.contracts.server_browser.v1.requests as fnt


class RequestBase(lib.RequestBase):
    data: fnt.RequestBase


class ServerListRequest(RequestBase):
    data: fnt.ServerListRequest
