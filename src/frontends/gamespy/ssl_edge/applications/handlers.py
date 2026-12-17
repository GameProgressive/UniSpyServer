from frontends.library.transport.local import LocalHandler


class HandshakeHandler(LocalHandler):
    def execute(self, edge):
        edge.handle(self._client.connection.handler.request)
