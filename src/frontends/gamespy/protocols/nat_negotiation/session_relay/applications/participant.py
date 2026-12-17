"""One UDP client per confirmed participant, scoped to its allocation."""

from frontends.library.abstractions.client import ClientBase
from frontends.library.transport.local import LocalSwitcher

from .handlers import ForwardHandler


class Switcher(LocalSwitcher):
    def _process_raw_request(self):
        client = self._client
        assert isinstance(client, Client)
        self.run(ForwardHandler, client.session, client.address, self._raw_request)


class Client(ClientBase):
    # The same endpoint may join several sessions concurrently.
    def join(self, session, address):
        self.session = session
        self.address = address
        self.connection.ip_endpoint = f"{session.id}/{self.connection.ip_endpoint}"
        self.on_connected()

    def _create_switcher(self, buffer: bytes):
        return Switcher(self, buffer)
