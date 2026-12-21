from http.server import BaseHTTPRequestHandler
from typing import cast

from frontends.gamespy.protocols.web_services.abstractions import handler as h

from ..aggregates.exceptions import (
    EXCEPTIONS,
)
from .contracts import (
    RequestBase,
    ResultBase,
)


class CmdHandlerBase(h.CmdHandlerBase):
    _request: RequestBase
    _result: ResultBase
    _http_handler: BaseHTTPRequestHandler

    def __init__(self, client: h.Client, request: h.RequestBase) -> None:
        super().__init__(client, request)
        self._http_handler = cast(
            BaseHTTPRequestHandler, self._client.connection.handler
        )
        self._exceptions_mapping = EXCEPTIONS

    def _prepare_data(self):
        self._request.verify_title()
        super()._prepare_data()
        self._temp_data["data"]["request_dict"].pop("secretKey", None)
