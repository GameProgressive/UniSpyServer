from frontends.dwc.transport import Client as ProtocolClient

from .switcher import Switcher


class Client(ProtocolClient):
    switcher_type = Switcher
