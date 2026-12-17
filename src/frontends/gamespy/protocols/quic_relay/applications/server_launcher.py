import argparse
import asyncio
from contextlib import asynccontextmanager
from functools import partial

from aioquic.asyncio.server import serve

import core.contracts.gamespy.quic_relay.wire as wire
from core.configs import CONFIG
from core.contracts.gamespy.quic_relay.settings import Relay, load
from core.settings import runtime_options
from frontends.library.network.quic.connection import configuration, read_key
from frontends.library.network.relay.session import (
    expire,
)

from .path import Identity
from .policy import Policy
from .server import Server


@asynccontextmanager
async def running(args):
    config = configuration(False, wire.ALPN)
    config.certificate = Identity.cert
    config.private_key = Identity.key
    legs = {}
    policy = Policy() if args.mode == "auto" else None
    factory = partial(
        Server,
        policy=policy,
        legs=legs,
        keys={read_key(p) for p in args.clients},
        port=args.nat_port,
        allow_auto=args.mode == "auto",
        qr_port=args.qr_port,
        nat_host=runtime_options.get("UNISPY_RELAY_NAT_HOST", "127.0.0.1"),
        qr_host=runtime_options.get("UNISPY_RELAY_QR_HOST", "127.0.0.1"),
    )
    server = await serve(
        args.bind, args.port, configuration=config, create_protocol=factory, retry=True
    )
    cleaner = asyncio.create_task(expire(legs))
    try:
        yield
    finally:
        cleaner.cancel()
        await asyncio.gather(cleaner, return_exceptions=True)
        server.close()
        if policy:
            await policy.http.aclose()
        for leg in legs.values():
            leg.close()


async def main(args):
    async with running(args):
        await asyncio.Event().wait()


if __name__ == "__main__":
    if "UNISPY_RELAY_CONFIG" in runtime_options:
        settings = load(Relay)
        if settings.mode == "direct":
            raise SystemExit("The relay frontend requires relay or auto mode")
        asyncio.run(main(settings))
        raise SystemExit(0)
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default=CONFIG.servers["QUICRelay"].listening_address)
    parser.add_argument(
        "--port", type=int, default=CONFIG.servers["QUICRelay"].listening_port
    )
    parser.add_argument(
        "--nat-port", type=int, default=CONFIG.servers["NatNegotiation"].listening_port
    )
    parser.add_argument(
        "--qr-port", type=int, default=CONFIG.servers["QueryReport"].listening_port
    )
    parser.add_argument("--mode", choices=["relay", "auto"], default="relay")
    parser.add_argument("--clients", nargs="+", required=True)
    asyncio.run(main(parser.parse_args()))
