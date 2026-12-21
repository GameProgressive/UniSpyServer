from frontends.library.transport.commands import OperationHandler as Base

from ..aggregates.enums import CommandName


class CmdHandlerBase(Base):
    commands = CommandName

    def _response_construct(self):
        from ..contracts.encoding import render

        if self._result.details is not None:
            render(self._result, self._request.application, self.operation)
            self._result.details = None
        super()._response_construct()
