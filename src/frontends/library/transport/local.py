"""Local commands use the connection context without a backend round trip."""

from typing import Any

from frontends.library.abstractions.handler import CmdHandlerBase
from frontends.library.abstractions.switcher import SwitcherBase


class LocalHandler(CmdHandlerBase):
    def __init__(self, client, *args):
        self._client = client
        self.args = args

    def _handle_exception(self, ex: Exception):
        raise ex

    def _run_command(self) -> None:
        self.result = self.execute(*self.args)

    def execute(self, *args: Any, **kwargs: Any) -> object:
        raise NotImplementedError


class LocalSwitcher(SwitcherBase):
    def _handle_exception(self, error: Exception):
        raise error

    def run(self, handler_type, *args):
        handler = handler_type(self._client, *args)
        self._handlers.append(handler)
        handler.handle()
        return handler.result
