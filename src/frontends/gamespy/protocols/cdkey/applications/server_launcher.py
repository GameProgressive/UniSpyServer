import threading
from socketserver import UDPServer
from time import monotonic

from core.listener import format_event
from frontends.gamespy.library.abstractions.connections import ServerParams
from frontends.gamespy.library.abstractions.server_launcher import ServiceBase
from frontends.gamespy.library.configs import CONFIG
from frontends.gamespy.library.exceptions.general import UniSpyException
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.library.network.udp_handler import UdpService

from ..contracts.responses import encode
from ..contracts.results import REAUTH_SECONDS, Reply
from .client import Client
from .handlers import KeymasterParams


class KeymasterUDP(UdpService):
    def __init__(self, param: ServerParams):
        params = KeymasterParams(param)
        super().__init__(params)
        self._challenge_sent = params.challenge_sent
        self._stop_expiry = threading.Event()
        self._expiry: threading.Thread | None = None

    def start(self) -> None:
        super().start()
        if self._expiry is None and not CONFIG.unittest.is_collect_request:
            self._expiry = threading.Thread(target=self._expire, name="CDKeyExpiry")
            self._expiry.start()

    def stop(self) -> None:
        self._stop_expiry.set()
        self._challenge_sent.set()
        if self._expiry is not None:
            self._expiry.join()
            self._expiry = None
        super().stop()

    def _expire(self) -> None:
        from frontends.library.network.envelope import service_body

        url = f"{CONFIG.frontend.backend.http_url}/GameSpy/CDKey/ExpireHandler"
        assert isinstance(self._server, UDPServer)
        # Poll promptly for pending proofs, including those left by a restart.
        # Ordinary idle listeners need only remove inactive server leases.
        active_until = monotonic() + REAUTH_SECONDS + 1
        try:
            while not self._stop_expiry.is_set():
                if monotonic() < active_until:
                    self._stop_expiry.wait(0.5)
                else:
                    self._challenge_sent.wait(30)
                if self._stop_expiry.is_set():
                    break
                if self._challenge_sent.is_set():
                    self._challenge_sent.clear()
                    active_until = monotonic() + REAUTH_SECONDS + 1
                try:
                    status, replies = backend.post_json(
                        url,
                        json=service_body(
                            self.unispy_param.config.model_copy(
                                update={
                                    "listening_port": self._server.server_address[1]
                                }
                            ),
                            {},
                        ),
                        timeout=(0.5, 1.0),
                    )
                    if status != 200 or not isinstance(replies, list):
                        raise UniSpyException("Unexpected expiry response")
                    for data in replies:
                        reply = Reply.model_validate(data)
                        packet = encode(reply)
                        self.unispy_param.logger.info(
                            format_event(
                                "send",
                                repr(packet),
                                prefix=f"[{reply.ip}:{reply.port}]",
                            )
                        )
                        self._server.socket.sendto(packet, (str(reply.ip), reply.port))
                except (OSError, UniSpyException, ValueError):
                    self.unispy_param.logger.error(
                        format_event("error", "CDKey expiry check failed")
                    )
        finally:
            backend.close()


class Service(ServiceBase):
    def __init__(self) -> None:
        super().__init__(
            config_name="CDKey", client_cls=Client, network_server_cls=KeymasterUDP
        )


if __name__ == "__main__":
    from frontends.gamespy.library.abstractions.server_launcher import ServicesFactory

    ServicesFactory([Service()]).start()
