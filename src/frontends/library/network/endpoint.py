"""A datagram endpoint owned by a selector or asyncio transport."""

from frontends.library.abstractions.connections import ServerParams, UdpConnectionBase


class EndpointConnection(UdpConnectionBase):
    def __init__(self, address, param: ServerParams, write):
        self.write = write
        self._attach(address, param)

    def send(self, data: object) -> None:
        if not isinstance(data, bytes):
            raise TypeError("Expected datagram bytes")
        self.write(data)
