from .events import EventClient as ProtocolClient
from .switcher import Switcher


class Client(ProtocolClient):
    switcher_type = Switcher
