from core.contracts.gateway import Response
from frontends.library.network.relay.routing import fanout, recipients
from frontends.library.transport.local import LocalHandler
from frontends.relay.abstractions.handler import CmdHandlerBase
from frontends.relay.contracts import requests
from frontends.relay.contracts.responses import _reply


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


class ForwardHandler(LocalHandler):
    def execute(self, session, source, packet):
        targets = recipients(session.clients, source)
        fanout(targets, lambda other: other.connection.send(packet))
