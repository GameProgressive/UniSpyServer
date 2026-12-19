"""Obtain a short-lived backend authorization over the private REST channel."""

import hashlib
from uuid import uuid4

import httpx

import core.contracts.relay_requests as fnt
from core.settings import runtime_options
from frontends.library.network.traffic import backend_exchange


class Policy:
    def __init__(self):
        self.node = str(uuid4())
        self.http = httpx.AsyncClient(timeout=2, trust_env=False)
        self.url = (
            runtime_options.get("UNISPY_RELAY_API_URL", "http://127.0.0.1:8080").rstrip(
                "/"
            )
            + "/Relay/AuthorizePath"
        )

    async def authorize(self, cookie, peers, cert):
        data = fnt.PathRequest(
            session=cookie,
            peers=peers,
            certificate_hash=hashlib.sha256(cert).hexdigest(),
        )
        first = peers[0]
        info = {
            "server_id": self.node,
            "client_ip": str(first.ip),
            "client_port": first.port,
        }
        try:
            payload = {"info": info, "data": data.model_dump(mode="json")}
            with backend_exchange(self.url, payload) as received:
                response = await self.http.post(self.url, json=payload)
                received(response)
            response.raise_for_status()
            return bytes.fromhex(
                fnt.PathResult.model_validate(response.json()["result"]).grant
            )
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return b""
