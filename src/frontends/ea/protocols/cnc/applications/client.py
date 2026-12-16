from frontends.library.network.http_listener import Client as ProtocolClient
from frontends.library.network.stream import SocketClient

from .switcher import Switcher


class Client(SocketClient, ProtocolClient):
    switcher_type = Switcher
