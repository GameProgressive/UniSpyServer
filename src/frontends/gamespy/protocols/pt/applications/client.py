from ..abstractions.contracts import RequestBase
from .switcher import Switcher


class Client:
    @staticmethod
    def exchange(name, packet, send):
        listener = RequestBase.listener(name)
        return Switcher.dispatch(listener.value, packet, send)
