"""Bridge one local UDP game socket to one provisioned QUIC seat."""

import argparse
import asyncio
import logging
from pathlib import Path

from . import wire
from .settings import Player
from .transport import reconnect
from .tunnel import PlayerTunnel


class Adapter(asyncio.DatagramProtocol):
    tunnel: PlayerTunnel | None = None

    def disconnected(self):
        self.tunnel = None

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if self.tunnel is not None:
            self.tunnel.send_packet(data)


async def main(args: Player):
    host = str(args.bind)
    transport, adapter = await asyncio.get_running_loop().create_datagram_endpoint(
        Adapter, local_addr=(host, args.local_port), remote_addr=(host, args.game_port)
    )
    try:
        await reconnect(args, adapter, PlayerTunnel, wire.ALPN)
    finally:
        transport.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    asyncio.run(
        main(Player.model_validate_json(parser.parse_args().config.read_bytes()))
    )
