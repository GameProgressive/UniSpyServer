from frontends.runtime.http import Client as ProtocolClient
from frontends.runtime.stream import SocketClient

from .switcher import Switcher


class Client(SocketClient, ProtocolClient):
    switcher_type = Switcher
