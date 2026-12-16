from frontends.library.network.stream import SocketClient as ProtocolClient

from .switcher import Switcher


class Client(ProtocolClient):
    switcher_type = Switcher
