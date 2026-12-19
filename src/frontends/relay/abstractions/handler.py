from frontends.library.transport.local import LocalHandler


class CmdHandlerBase(LocalHandler):
    @property
    def node(self):
        from frontends.relay.applications.client import Control

        assert isinstance(self._client, Control)
        return self._client.node
