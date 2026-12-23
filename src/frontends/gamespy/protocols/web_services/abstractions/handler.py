import frontends.gamespy.library.abstractions.handler as lib

from ..applications.client import Client
from .contracts import RequestBase


class CmdHandlerBase(lib.CmdHandlerBase):
    _client: Client

    def __init__(self, client: Client, request: RequestBase) -> None:
        assert isinstance(client, Client)
        assert issubclass(type(request), RequestBase)
        super().__init__(client, request)

    def _response_construct(self):
        super()._response_construct()
        if self._response is not None:
            self._response._request = self._request

    def _prepare_data(self):
        super()._prepare_data()
        if self._request.debug_request is None:
            self._temp_data["data"].pop("debug_request", None)
