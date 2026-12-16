"""One authenticated backend exchange per parsed packet. Never retry mutations."""

from core.configs import CONFIG
from core.contracts.gateway import MAX_BYTES
from core.contracts.listeners import rpc_token
from frontends.library.network.backend_client import backend


def send(path: str, envelope: dict) -> dict:
    with backend.post(
        f"{CONFIG.backend.http_url}{path}",
        json=envelope,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + rpc_token(),
        },
        timeout=(2, 30),
    ) as reply:
        if reply.status_code != 200 or len(reply.content) > 2 * MAX_BYTES:
            raise ValueError("Failed RPC")
        return reply.json()["result"]
