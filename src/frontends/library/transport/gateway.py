"""Send commands on behalf of the connection that supplied the packet."""

from core.contracts.gateway import Request, Response
from core.contracts.listeners import ENDPOINTS
from core.exceptions.general import UniSpyException
from frontends.library.abstractions.client import ClientBase
from frontends.library.network.envelope import bind_sender
from frontends.library.transport.dispatch import PacketSwitcher
from frontends.library.transport.rest import send


class GatewayClient(ClientBase):
    codecs: dict[tuple[str, str], object] | None = None
    switcher_type: type[PacketSwitcher]

    def exchange(self, packet: Request) -> Response:
        post = bind_sender(
            send,
            self.server_config.server_id,
            self.connection.remote_ip,
            self.connection.remote_port,
        )
        return self.dispatch_packet(packet, post, self.codecs)

    def dispatch_packet(self, packet: Request, post, channels=None) -> Response:
        name = self.server_config.server_name
        if len(packet.body) > ENDPOINTS[name].limit:
            return Response(status=413)
        try:
            reply = self.dispatch_frame(
                packet.body,
                switcher=self.switcher_type(self, name, packet, post, channels),
            )
            if not isinstance(reply, Response):
                raise TypeError("Expected a protocol response")
            return reply
        except (UniSpyException, ValueError, KeyError, TypeError, AttributeError):
            return Response(status=502, close=True)
