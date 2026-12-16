from ..abstractions.contracts import RequestBase
from .switcher import Switcher


class Client:
    @staticmethod
    def exchange(name, packet, send, channels=None):
        from frontends.ea.library.frames import dispatch

        return dispatch(name, packet, send)

    @staticmethod
    def invoke(operation, name, packet, command, send, prefix):
        listener = RequestBase.listener(name)
        return Switcher.dispatch(
            operation, listener.value, packet, command, send, prefix
        )
