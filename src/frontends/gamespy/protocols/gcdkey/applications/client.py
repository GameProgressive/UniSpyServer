from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.protocols.gcdkey.applications.switcher import Switcher


class Client(ClientBase):
    def _create_switcher(self, buffer: bytes) -> Switcher:
        return Switcher(self, buffer)

    # Never copy authentication frames, hashes or proofs into packet logs.
    def log_network_receving(self, data: object) -> None:
        self.log_debug("GCDKey datagram received")

    def log_network_sending(self, data: object) -> None:
        self.log_debug("GCDKey reply sent")

    def log_network_upload(self, data: object) -> None:
        self.log_debug("GCDKey backend request")

    def log_network_fetch(self, data: object) -> None:
        self.log_debug("GCDKey backend response")
