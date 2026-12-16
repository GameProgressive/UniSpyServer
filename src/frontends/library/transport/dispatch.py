"""A single command context per packet, tied to the live protocol client."""

from typing import Any, ClassVar
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.switcher import SwitcherBase


class PacketSwitcher(SwitcherBase):
    def __init__(self, client: ClientBase, name, packet, post, channels=None):
        super().__init__(client, packet.body)
        self.name = name
        self.packet = packet
        self.post = post
        self.channels = channels

    def command(self, cls):
        handler = cls(self._client, self.post)
        self._handlers.append(handler)
        return handler

    def _handle_exception(self, error: Exception):
        # The owning transport maps failures to HTTP errors or stream closure.
        raise error


class OperationSwitcher(PacketSwitcher):
    """Select a protocol command only after decoding its wire representation."""

    api: ClassVar[Any]
    prefix: ClassVar[str]
    handlers: ClassVar[dict]
    protocol_error: ClassVar[type[ValueError]]

    @staticmethod
    def listener(name: str) -> Any:
        raise NotImplementedError

    def decode_command(self, operation, command):
        return command

    def invoke(self, packet, command):
        name = self.listener(self.name).value
        operation = self.api.identify(packet.method, packet.path, command)
        handler = self.handlers.get(operation)
        if handler is None:
            raise self.protocol_error("Unknown command")
        decoded = self.decode_command(operation, command)
        return self.command(handler).dispatch_operation(
            operation, name, packet, decoded, self.prefix
        )
