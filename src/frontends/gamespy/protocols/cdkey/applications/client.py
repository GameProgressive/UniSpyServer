from frontends.gamespy.library.abstractions.client import ClientBase

from .switcher import Switcher


class Client(ClientBase):
    def _create_switcher(self, buffer: bytes) -> Switcher:
        return Switcher(self, buffer)
