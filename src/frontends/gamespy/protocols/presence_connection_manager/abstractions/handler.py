import frontends.gamespy.library.abstractions.handler as lib
from frontends.gamespy.protocols.presence_connection_manager.abstractions.contracts import (
    RequestBase,
    ResultBase,
)
from frontends.gamespy.protocols.presence_connection_manager.aggregates.enums import (
    LoginStatus,
)
from frontends.gamespy.protocols.presence_connection_manager.aggregates.exceptions import (
    EXCEPTIONS,
    GPException,
)
from frontends.gamespy.protocols.presence_connection_manager.applications.client import (
    Client,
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

    def _handle_exception(self, ex) -> None:
        if isinstance(ex, GPException):
            self._client.send(ex)
        super()._handle_exception(ex)


class LoginedHandlerBase(CmdHandlerBase):
    def _request_check(self) -> None:
        if self._client.info.login_status != LoginStatus.COMPLETED:
            raise GPException("please login first.")
        super()._request_check()
