import argparse
import asyncio
import ipaddress
import logging
import ssl
from functools import partial

from aioquic.asyncio.client import connect

import core.contracts.gamespy.quic_relay.wire as wire
from core.configs import CONFIG
from frontends.library.network.quic.connection import configuration, read_key
from frontends.library.network.relay.session import (
    expire,
)
from frontends.library.network.tls.identity import CERTIFICATE_PEM

from ..aggregates.exceptions import RegistrationError
from .adapter import Adapter
from .player import PlayerTunnel


async def run(args, adapter):
    config = configuration(True, wire.ALPN)
    config.verify_mode = ssl.CERT_REQUIRED
    config.cadata = CERTIFICATE_PEM
    config.server_name = "unispy.invalid"
    key = read_key(args.client_key)
    delay = 1
    while True:
        probes = None
        try:
            async with connect(
                args.server,
                args.port,
                configuration=config,
                create_protocol=partial(PlayerTunnel, adapter=adapter),
            ) as tunnel:
                if not isinstance(tunnel, PlayerTunnel):
                    raise TypeError("Expected a relay tunnel")
                for _ in range(5):
                    tunnel.send(wire.HELLO, (0, 0), key)
                    try:
                        await asyncio.wait_for(tunnel.ready.wait(), 1)
                        break
                    except TimeoutError:
                        continue
                else:
                    raise RegistrationError("Relay did not accept registration")
                delay = 1
                logging.info("QUIC relay ready")
                if adapter.auto:
                    probes = asyncio.create_task(tunnel.check_paths())
                while tunnel.established:
                    await asyncio.sleep(5)
                    # aioquic shields its ping future. Close before awaiting
                    # a timed-out ping to consume the connection error.
                    ping = asyncio.create_task(tunnel.ping())
                    done, _ = await asyncio.wait({ping}, timeout=5)
                    if not done:
                        tunnel.close()
                    await ping
        except (ConnectionError, OSError, TimeoutError) as exc:
            logging.warning("Relay unavailable (%s)", type(exc).__name__)
        finally:
            adapter.tunnel = None
            if probes:
                probes.cancel()
                await asyncio.gather(probes, return_exceptions=True)
            for game in adapter.games.values():
                game.path = None
                game.next_offer = 0
        await asyncio.sleep(delay)
        delay = min(15, 2 * delay)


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
