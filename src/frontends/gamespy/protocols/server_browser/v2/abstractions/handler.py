from frontends.gamespy.library.abstractions.handler import CmdHandlerBase as CMB

from ..aggregates.encryption import (
    EnctypeX,
)
from ..applications.client import Client
from .contracts import (
    RequestBase,
    ResponseBase,
    ResultBase,
    ServerListUpdateOptionRequestBase,
    ServerListUpdateOptionResponseBase,
    ServerListUpdateOptionResultBase,
)


class CmdHandlerBase(CMB):
    _client: Client
    _request: RequestBase
    _result: ResultBase
    _response: ResponseBase

    def __init__(self, client: Client, request: RequestBase) -> None:
        assert isinstance(client, Client)
        assert issubclass(type(request), RequestBase)
        super().__init__(client, request)


class ServerListUpdateOptionHandlerBase(CmdHandlerBase):
    _request: ServerListUpdateOptionRequestBase
    _result: ServerListUpdateOptionResultBase
    _response: ServerListUpdateOptionResponseBase

    def _data_operate(self) -> None:
        # query game secret key
        super()._data_operate()
        self._client.info.client_challenge = self._request.client_challenge
        self._client.info.game_secret_key = self._result.game_secret_key

    def _response_send(self) -> None:
        with self._client.output_lock:
            self._client.refresh = None
            self._client.crypto = EnctypeX(
                self._result.game_secret_key, self._request.client_challenge
            )
            super()._response_send()
            self._client.crypto = None
