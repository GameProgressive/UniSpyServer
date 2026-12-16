from frontends.gamespy.library.abstractions.server_launcher import (
    ServiceBase,
    ServicesFactory,
)
from frontends.gamespy.library.configs import CONFIG
from frontends.gamespy.library.network.udp_handler import UdpService
from frontends.gamespy.protocols.game_traffic_relay.applications.client import Client
from frontends.gamespy.protocols.game_traffic_relay.applications.connection import (
    ConnectionListener,
)
from frontends.gamespy.protocols.game_traffic_relay.contracts.requests import (
    GtrHeartbeatData,
)


class Service(ServiceBase):
    def __init__(self) -> None:
        listener_state = self.listener = ConnectionListener()

        class Player(Client):
            listener = listener_state

        class Network(UdpService):
            def stop(self):
                try:
                    super().stop()
                finally:
                    listener_state.cleanup(close=True)

        super().__init__(
            config_name="GameTrafficRelay",
            client_cls=Player,
            network_server_cls=Network,
        )

    def _post_task(self):
        super()._post_task()
        self.__gtr_heartbeat()

    def __gtr_heartbeat(self):
        assert self.config
        req = GtrHeartbeatData(
            client_count=self.listener.cleanup(),
        )

        req_str = req.model_dump(mode="json")
        from frontends.library.network.envelope import service_body

        data_to_send = service_body(self.config, req_str)
        import json

        data_to_send_str = json.dumps(data_to_send)
        self._heartbeat_to_backend(
            f"{CONFIG.backend.http_url}/GameSpy/GameTrafficRelay/Heartbeat",
            data_to_send_str,
        )


if __name__ == "__main__":
    from frontends.gamespy.library.extentions.debug_helper import DebugHelper

    gtr = Service()
    helper = DebugHelper("./frontends/", ServicesFactory([gtr]))
    helper.start()
