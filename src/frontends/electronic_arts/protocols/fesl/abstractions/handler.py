from frontends.library.transport.commands import OperationHandler as Base

from ..aggregates.enums import CommandName


class CmdHandlerBase(Base):
    commands = CommandName
