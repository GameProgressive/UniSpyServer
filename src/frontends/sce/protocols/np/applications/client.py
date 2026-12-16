from ..abstractions.contracts import RequestBase
from .switcher import Switcher


class Client:
    @staticmethod
    def exchange(name, packet, send, channels=None):
        from ..contracts.wire import exchange

        return exchange(name, packet, send)

    @staticmethod
    def invoke(operation, name, packet, command, send, prefix):
        listener = RequestBase.listener(name)
        return Switcher.dispatch(
            operation, listener.value, packet, command, send, prefix
        )
