import backends.library.abstractions.contracts as lib
import core.contracts.server_browser.v1.requests as fnt


class ServerListRequest(lib.RequestBase):
    data: fnt.ServerListRequest
