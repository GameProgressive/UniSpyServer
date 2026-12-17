from concurrent.futures import Future, ThreadPoolExecutor

from frontends.gamespy.library.abstractions.server_launcher import (
    ServiceBase,
    ServicesFactory,
)
from frontends.gamespy.library.network.tcp_handler import TcpService

from .client import Client


class Service(ServiceBase):
    def __init__(self):
        super().__init__(
            config_name="ServerBrowserV2",
            client_cls=Client,
            network_server_cls=TcpService,
        )

        self._workers = ThreadPoolExecutor(
            max_workers=4, thread_name_prefix="sb-refresh"
        )
        self._inflight: dict[Client, Future[None]] = {}
        self._scheduler.every(3).seconds.do(self._push_updates)

    def _push_updates(self) -> None:
        self._inflight = {
            client: task for client, task in self._inflight.items() if not task.done()
        }
        for peer in list((Client.pool or {}).values()):
            if (
                isinstance(peer, Client)
                and peer.refresh is not None
                and peer not in self._inflight
            ):
                self._inflight[peer] = self._workers.submit(self._refresh, peer)

    @staticmethod
    def _refresh(client: Client) -> None:
        callback = client.refresh
        if callback is not None:
            try:
                callback()
            except Exception as exc:
                client.log_warn(f"Server list refresh failed: {type(exc).__name__}")


if __name__ == "__main__":
    ServicesFactory([Service()]).start()
