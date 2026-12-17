import asyncio
import logging
import signal
from contextlib import suppress

from .client import Config, run


async def main():
    task = asyncio.create_task(run(Config.from_config(), asyncio.Event()))
    with suppress(NotImplementedError):
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, task.cancel)
    with suppress(asyncio.CancelledError):
        await task


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
