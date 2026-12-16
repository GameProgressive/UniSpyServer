"""Control requests only. No REST round trip on the game packet path."""

import httpx

from core.configs import CONFIG
import core.contracts.relay_requests as fnt


def control_client():
    return httpx.Client(
        base_url=CONFIG.frontend.backend.http_url, timeout=1, trust_env=False
    )


class LeaseClient:
    def __init__(self, config):
        self.info = dict(
            server_id=str(config.server_id),
            client_ip=config.listening_address,
            client_port=config.listening_port,
        )
        self.http = control_client()

    def send(self, command: fnt.LeaseCommand) -> fnt.LeaseResult:
        try:
            reply = self.http.post(
                "/GameSpy/Relay/Lease",
                json={"info": self.info, "data": command.model_dump(mode="json")},
            )
            reply.raise_for_status()
            return fnt.LeaseResult.model_validate(reply.json()["result"])
        except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
            raise OSError("Relay lease service unavailable") from exc
