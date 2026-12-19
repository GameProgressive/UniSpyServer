"""Shared server lifecycle, verified player connections and reconnect policy."""

import asyncio
import logging
import ssl
from contextlib import asynccontextmanager
from functools import partial
from typing import Protocol, cast

from aioquic.asyncio.client import connect
from aioquic.asyncio.server import serve

from frontends.library.network.quic.connection import configuration, read_key
from frontends.library.network.tls.identity import CERTIFICATE_PEM

from .path import Identity


class PlayerConnection(Protocol):
    ready: asyncio.Event
    established: bool

    def register(self, key: bytes) -> None: ...
    async def wait_closed(self) -> None: ...
    async def ping(self) -> None: ...
    def close(self) -> None: ...


async def keep_alive(tunnel: PlayerConnection):
    while tunnel.established:
        try:
            await asyncio.wait_for(tunnel.wait_closed(), timeout=5)
            return
        except TimeoutError:
            if not tunnel.established:
                return
        ping = asyncio.create_task(tunnel.ping())
        try:
            done, _ = await asyncio.wait({ping}, timeout=5)
            if not done:
                tunnel.close()
                raise TimeoutError("Relay heartbeat timed out")
            await ping
        finally:
            if not ping.done():
                ping.cancel()
                await asyncio.gather(ping, return_exceptions=True)


class RegistrationError(ConnectionError):
    pass


@asynccontextmanager
async def listen(args, alpn, factory):
    config = configuration(False, alpn)
    config.certificate = Identity.cert
    config.private_key = Identity.key
    server = await serve(
        str(args.bind),
        args.port,
        configuration=config,
        create_protocol=factory,
        retry=True,
    )
    try:
        yield server
    finally:
        server.close()
        await asyncio.sleep(0)  # Let the datagram transport release its port.


async def reconnect(args, adapter, tunnel_cls, alpn):
    config = configuration(True, alpn)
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
                create_protocol=partial(tunnel_cls, adapter=adapter),
            ) as connection:
                if not isinstance(connection, tunnel_cls):
                    raise TypeError("Expected a relay tunnel")
                tunnel = cast(PlayerConnection, connection)
                for _ in range(5):
                    tunnel.register(key)
                    try:
                        await asyncio.wait_for(tunnel.ready.wait(), 1)
                        break
                    except TimeoutError:
                        continue
                else:
                    raise RegistrationError("Relay did not accept registration")
                delay = 1
                logging.info("QUIC relay ready")
                if getattr(adapter, "auto", False):
                    probes = asyncio.create_task(getattr(connection, "check_paths")())
                await keep_alive(tunnel)
        except (ConnectionError, OSError, TimeoutError) as exc:
            logging.warning("Relay unavailable (%s)", type(exc).__name__)
        finally:
            adapter.tunnel = None
            if probes:
                probes.cancel()
                await asyncio.gather(probes, return_exceptions=True)
            adapter.disconnected()
        await asyncio.sleep(delay)
        delay = min(15, 2 * delay)
