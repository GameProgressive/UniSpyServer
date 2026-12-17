from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests
from ..contracts.responses import _reply
from core.contracts.gateway import Response


class CreateHandler(CmdHandlerBase):
    def execute(self, h):
        return _reply(self.node.allocate(requests.session(h)), 201)


class AddHandler(CmdHandlerBase):
    def execute(self, h, key):
        return _reply(self.node.update(key, add=requests.participant(h).participant))


class RemoveHandler(CmdHandlerBase):
    def execute(self, key):
        self.node.update(key, remove=True)
        return Response(status=204)


class InfoHandler(CmdHandlerBase):
    def execute(self, cluster=False):
        return _reply([self.node.info()] if cluster else self.node.info())


class SessionHandler(CmdHandlerBase):
    def execute(self, key):
        return _reply(self.node.update(key))
