import frontends.gamespy.library.abstractions.handler as lib

from ..aggregates.enums import (
    LoginStatus,
)
from ..aggregates.exceptions import (
    EXCEPTIONS,
    GPException,
)
from ..applications.client import (
    Client,
)
from .contracts import (
    RequestBase,
    ResultBase,
)


class CmdHandlerBase(lib.CmdHandlerBase):
    _client: Client
    _request: RequestBase
    _result: ResultBase

    def __init__(self, client: Client, request: RequestBase) -> None:
        assert isinstance(client, Client)
        assert issubclass(type(request), RequestBase)
        self._exceptions_mapping = EXCEPTIONS

        super().__init__(client, request)


class LoginedHandlerBase(CmdHandlerBase):
    def _request_check(self) -> None:
        if self._client.info.login_status != LoginStatus.COMPLETED:
            raise GPException("please login first.")
        super()._request_check()
