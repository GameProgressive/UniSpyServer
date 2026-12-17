from frontends.gamespy.library.abstractions.server_launcher import (
    ServiceBase,
    ServicesFactory,
)
from frontends.gamespy.library.network.udp_handler import UdpService
from frontends.library.network.udp_handler import FullDatagramServer

from .client import Client
from .relay import RelayPorts


class Network(UdpService):
    server_cls = FullDatagramServer
    _server: FullDatagramServer

    def __init__(self, param):
        super().__init__(param)
        ports = self.ports = RelayPorts(self._server, range(30001, 30065))

        class Player(Client):
            relay = ports

        param.client_cls = Player

    def start(self):
        if not self.ports.worker.is_alive():
            config = self.unispy_param.config.model_copy(
                update={"listening_port": self.ports.main.getsockname()[1]}
            )
            self.ports.leases.bind(config)
            self.ports.renewals.start()
            self.ports.worker.start()
        super().start()

    def stop(self):
        self.ports.close()
        super().stop()


class Service(ServiceBase):
    server: UdpService

    def __init__(self) -> None:
        super().__init__(
            config_name="NatNegotiation",
            client_cls=Client,
            network_server_cls=Network,
        )


def services():
    """Keep optional multi-party relay sockets with the negotiation listener."""
    from core.settings import runtime_options

    negotiation = Service()
    if runtime_options.get("UNISPY_URS_ENABLED") != "1":
        return [negotiation]
    from ..session_relay.applications.server_launcher import Service as SessionRelay

    try:
        return [negotiation, SessionRelay()]
    except Exception:
        negotiation.stop()
        raise


if __name__ == "__main__":
    from frontends.gamespy.library.extentions.debug_helper import DebugHelper

    helper = DebugHelper("./frontends/", ServicesFactory(services()))
    helper.start()
