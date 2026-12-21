"""A single command context per packet, tied to the live protocol client."""

from typing import Any, ClassVar

from frontends.library.transport.routes import route_for

from ..abstractions.client import ClientBase
from ..abstractions.switcher import SwitcherBase
from .commands import OperationHandler, PacketHandler


class PacketClient(ClientBase):
    """One request context at a time for each socket or datagram."""

    switcher_type: type["PacketSwitcher"]
    disconnect_sent = False

    def process_packet(self, name, packet, post, *, channels=None, switcher_type=None):
        factory = switcher_type or self.switcher_type
        switcher = factory(self, name, packet, post, channels)
        return self.dispatch_frame(packet.body, switcher=switcher)


class PacketSwitcher(SwitcherBase):
    def __init__(self, client: PacketClient, name, packet, post, channels=None):
        super().__init__(client, packet.body)
        self.name = name
        self.packet = packet
        self.post = post
        self.channels = channels

    def _create_cmd_handlers(self, name: object, raw_request: object) -> PacketHandler:
        if not isinstance(name, type) or not issubclass(name, PacketHandler):
            raise TypeError("Expected a concrete packet handler")
        handler = name(self._client, self.post)
        self._handlers.append(handler)
        return handler

    def _handle_exception(self, error: Exception):
        # The owning transport maps failures to HTTP errors or stream closure.
        raise error


class RoutedSwitcher(PacketSwitcher):
    """The protocol codec calls back with each validated request in wire order."""

    handler_type: ClassVar[type[PacketHandler]]
    codec: ClassVar[Any]
    listener: ClassVar[Any]

    def _process_raw_request(self):
        name = self.listener(self.name).value

        def call(clean, command=None):
            fields = clean.model_dump(mode="json")
            fields["listener"] = name
            if command is not None:
                fields.update(command.model_dump(mode="json", exclude={"headers"}))
            handler = self._create_cmd_handlers(self.handler_type, clean)
            return handler.dispatch(route_for(name, clean), fields)

        return self.codec(name, self.packet, call)


class OperationSwitcher(PacketSwitcher):
    """Select a protocol command only after decoding its wire representation."""

    api: ClassVar[Any]

    @staticmethod
    def identify(method: str, path: str, command: Any) -> str | None:
        raise NotImplementedError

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
        operation = self.identify(packet.method, packet.path, command)
        handler = self.handlers.get(operation)
        if handler is None:
            raise self.protocol_error("Unknown command")
        decoded = self.decode_command(operation, command)
        if packet.method == "CLOSE":
            # A protocol close can carry deliveries. Never send it again on EOF.
            assert isinstance(self._client, PacketClient)
            self._client.disconnect_sent = True

        instance = self._create_cmd_handlers(handler, decoded)
        assert isinstance(instance, OperationHandler)
        return instance.dispatch_operation(
            operation, name, packet, decoded, self.prefix
        )
