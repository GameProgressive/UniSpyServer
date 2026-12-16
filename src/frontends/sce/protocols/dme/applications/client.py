from ..abstractions.contracts import RequestBase
from .switcher import Switcher


class Client:
    @staticmethod
    def exchange(name, packet, send, channels=None):
        from frontends.sce.library.medius.session import exchange

        return exchange(name, packet, send, channels)

    @staticmethod
    def invoke(operation, name, packet, command, send, prefix):
        listener = RequestBase.listener(name)
        if command.tag not in (-1, 5):
            from frontends.sce.library.medius.application import decode

            command = decode(command, operation)
        return Switcher.dispatch(
            operation, listener.value, packet, command, send, prefix
        )
