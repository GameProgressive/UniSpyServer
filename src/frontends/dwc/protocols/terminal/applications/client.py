from frontends.dwc.transport import TerminalClient as ProtocolClient

from .switcher import Switcher


class Client(ProtocolClient):
    switcher_type = Switcher
