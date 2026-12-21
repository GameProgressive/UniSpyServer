from frontends.gamespy.library.title_keys import TITLE_KEYS
from core.contracts.server_browser.v2.exceptions import SBException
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
        key = TITLE_KEYS.get(self._request.game_name)
        if not key:
            raise SBException("Unknown game compatibility key")
        super()._data_operate()
        self._client.info.client_challenge = self._request.client_challenge
        self._client.info.game_secret_key = key

    def _response_send(self) -> None:
        with self._client.output_lock:
            self._client.refresh = None
            self._client.crypto = EnctypeX(
                self._client.info.game_secret_key, self._request.client_challenge
            )
            super()._response_send()
            self._client.crypto = None
