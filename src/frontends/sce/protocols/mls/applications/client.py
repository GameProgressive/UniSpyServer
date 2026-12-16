from frontends.runtime.stream import SocketClient as ProtocolClient

from .switcher import Switcher


class Client(ProtocolClient):
    switcher_type = Switcher
