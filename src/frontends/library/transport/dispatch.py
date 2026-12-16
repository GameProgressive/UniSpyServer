"""A single command context per packet, tied to the live protocol client."""

from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.switcher import SwitcherBase


class PacketSwitcher(SwitcherBase):
    def __init__(self, client: ClientBase, name, packet, post, channels=None):
        super().__init__(client, packet.body)
        self.name = name
        self.packet = packet
        self.post = post
        self.channels = channels

    def command(self, cls):
        handler = cls(self._client, self.post)
        self._handlers.append(handler)
        return handler
