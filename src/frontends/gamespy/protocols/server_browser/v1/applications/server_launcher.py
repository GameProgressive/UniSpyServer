from frontends.gamespy.library.abstractions.server_launcher import (
    ServiceBase,
    ServicesFactory,
)
from frontends.gamespy.library.network.tcp_handler import TcpService

from .client import Client


class Service(ServiceBase):
    def __init__(self):
        super().__init__(
            config_name="ServerBrowserV1",
            client_cls=Client,
            network_server_cls=TcpService,
        )


if __name__ == "__main__":
    ServicesFactory([Service()]).start()
