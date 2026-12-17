"""One REST exchange per parsed packet. Never retry mutations."""

from core.configs import CONFIG
from core.contracts.gateway import MAX_BYTES

from ..network.backend_client import backend
from ..recorder import recorder


def send(path: str, envelope: dict) -> dict:
    with backend.post(
        f"{CONFIG.frontend.backend.http_url}{path}",
        json=envelope,
        headers={
            "Content-Type": "application/json",
        },
        timeout=(2, 30),
    ) as reply:
        if reply.status_code != 200 or len(reply.content) > 2 * MAX_BYTES:
            raise ValueError("Backend POST failed")
        result = reply.json()
        recorder.event("backend_response", payload=result)
        return result["result"]
