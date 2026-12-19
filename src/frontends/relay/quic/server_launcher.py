"""Run a v2 relay independently or in the UDP service's lifecycle."""

import argparse
import asyncio
from concurrent.futures import Future
from pathlib import Path
from threading import Event, Thread
from time import monotonic

from core.configs import CONFIG
from core.listener import format_event
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.connections import NetworkServiceBase
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.relay.leases import LeaseClient

from .server import running
from .settings import Relay


class Service(ServiceBase):
    def __init__(self, settings: Relay):
        config = CONFIG.servers["QUICRelay"].model_copy(
            update={
                "listening_address": str(settings.bind),
                "listening_port": settings.port,
            }
        )
        ready: Future[None] = Future()
        stopped = Event()

        class Network(NetworkServiceBase):
            def start(self):
                self._thread = Thread(target=self.run, name="quic-relay")
                self._thread.start()
                ready.result(timeout=30)

            def run(self):
                try:
                    asyncio.run(self.serve())
                except Exception as exc:
                    if not ready.done():
                        ready.set_exception(exc)
                    else:
                        self.unispy_param.logger.error(
                            format_event(
                                "error", "QUIC relay stopped: " + type(exc).__name__
                            )
                        )
                        self.failure = exc

            async def serve(self):
                leases = LeaseClient()
                leases.bind(config)
                try:
                    async with running(settings, leases) as (_, rooms):
                        ready.set_result(None)
                        while not stopped.is_set():
                            await asyncio.sleep(0.2)
                            for room in rooms:
                                if stopped.is_set():
                                    break
                                if monotonic() >= room.refresh_at:
                                    try:
                                        await room.refresh(leases)
                                    except OSError:
                                        if monotonic() >= room.expires:
                                            raise
                                        room.refresh_at = monotonic() + 1
                finally:
                    leases.http.close()

            def stop(self):
                stopped.set()
                if self._thread:
                    self._thread.join()
                    self._thread = None

        super().__init__(config, ClientBase, Network)
        self._scheduler.every(1).seconds.do(self.check_worker)

    def check_worker(self):
        failure = getattr(self._network_server, "failure", None)
        if failure:
            raise RuntimeError("QUIC relay worker failed") from failure


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    settings = Relay.model_validate_json(parser.parse_args().config.read_bytes())
    ServicesFactory([Service(settings)]).start()
