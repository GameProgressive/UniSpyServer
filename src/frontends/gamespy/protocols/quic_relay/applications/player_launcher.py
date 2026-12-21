import argparse
import asyncio
import ipaddress
import logging

import frontends.gamespy.protocols.quic_relay.contracts.wire as wire
from core.configs import CONFIG
from frontends.library.network.relay.session import expire
from frontends.relay.quic.transport import reconnect

from .adapter import Adapter
from .player import PlayerTunnel


async def run(args, adapter):
    await reconnect(args, adapter, PlayerTunnel, wire.ALPN)


async def main(args):
    if not ipaddress.IPv4Address(args.bind).is_loopback:
        raise ValueError("The game-facing socket must use IPv4 loopback")
    adapter = Adapter(args.bind, args.mode == "auto")
    transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
        lambda: adapter, local_addr=(args.bind, args.nat_port)
    )
    try:
        if args.qr_port:
            await asyncio.get_running_loop().create_datagram_endpoint(
                lambda: adapter.qr, local_addr=(args.bind, args.qr_port)
            )
        await asyncio.gather(expire(adapter.games), run(args, adapter))
    finally:
        transport.close()
        if hasattr(adapter.qr, "transport"):
            adapter.qr.transport.close()
        for game in adapter.games.values():
            game.close()


if __name__ == "__main__":
    from core.contracts.gamespy.quic_relay.settings import Player, load
    from core.settings import runtime_options

    logging.basicConfig(level=logging.INFO)
    if "UNISPY_RELAY_CONFIG" in runtime_options:
        settings = load(Player)
        if settings.mode == "direct":
            raise SystemExit("The QUIC player requires relay or auto mode")
        asyncio.run(main(settings))
        raise SystemExit(0)

    parser = argparse.ArgumentParser()
    parser.add_argument("--server", required=True)
    parser.add_argument(
        "--port", type=int, default=CONFIG.servers["QUICRelay"].listening_port
    )
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument(
        "--nat-port", type=int, default=CONFIG.servers["NatNegotiation"].listening_port
    )
    parser.add_argument("--mode", choices=["relay", "auto"], default="relay")
    parser.add_argument("--qr-port", type=int, default=0)
    parser.add_argument("--client-key", required=True)
    asyncio.run(main(parser.parse_args()))
