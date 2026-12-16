from ..abstractions.contracts import RequestBase
from .switcher import Switcher


class Client:
    @staticmethod
    def invoke(operation, name, packet, command, send, prefix):
        listener = RequestBase.listener(name)
        return Switcher.dispatch(
            operation, listener.value, packet, command, send, prefix
        )
