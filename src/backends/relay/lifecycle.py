import os
from contextlib import asynccontextmanager

from core.relay.settings import Relay, load


@asynccontextmanager
async def managed_relay():
    settings = load(Relay)
    if settings.mode == "direct":
        yield settings.mode if "UNISPY_RELAY_CONFIG" in os.environ else None
    else:
        from backends.relay.server import running

        async with running(settings):
            yield settings.mode
