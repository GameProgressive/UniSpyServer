from abc import abstractmethod

from core.contracts.http_data import HttpData
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.handler import CmdHandlerBase


class SwitcherBase:
    """Parse the entire frame before dispatching commands in wire order."""

    _handlers: list[CmdHandlerBase]
    _requests: list[tuple[object, object]]
    _raw_request: bytes | str | HttpData
    _client: ClientBase

    def __init__(self, client: ClientBase, raw_request: bytes | str | HttpData) -> None:
        assert isinstance(client, ClientBase)
        assert isinstance(raw_request, (str, bytes, HttpData))
        self._client = client
        self._raw_request = raw_request
        self._handlers = []
        self._requests = []

    def handle(self) -> object:
        try:
            self._process_raw_request()
            for name, raw in self._requests:
                handler = self._create_cmd_handlers(name, raw)
                if handler is None:
                    self._client.log_warn(f"Ignored command {name}")
                    continue
                self._handlers.append(handler)
            for handler in self._handlers:
                handler.handle()
        except Exception as e:
            from frontends.library.exceptions.general import handle_exception

            handle_exception(e, self._client)

    @abstractmethod
    def _process_raw_request(self) -> None:
        pass

    @abstractmethod
    def _create_cmd_handlers(
        self, name: object, raw_request: object
    ) -> CmdHandlerBase | None:
        pass
