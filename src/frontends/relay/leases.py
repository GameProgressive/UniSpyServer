"""Control requests only. No REST round trip on the game packet path."""

from time import monotonic

import httpx

import core.contracts.base as core
import core.contracts.relay_requests as fnt
from core.configs import CONFIG, ServerConfig
from frontends.library.network.frontend_token import grant
from frontends.library.network.traffic import backend_exchange


def control_client():
    if CONFIG.frontend.backend.secure and not grant.context:
        grant.configure()

    def authorize(request):
        request.headers.update(grant.headers(str(request.url)))

    return httpx.Client(
        event_hooks={"request": [authorize]},
        verify=grant.context or True,
        base_url=CONFIG.frontend.backend.http_url,
        timeout=1,
        trust_env=False,
    )


class LeaseClient:
    info: core.ClientInfo

    def __init__(self):
        self.http = control_client()

    def bind(self, config: ServerConfig) -> None:
        self.info = core.ClientInfo(
            server_id=config.server_id,
            client_ip=config.listening_address,
            client_port=config.listening_port,
        )

    def send(self, command: fnt.LeaseCommand) -> fnt.LeaseResult:
        try:
            payload = {
                "info": self.info.model_dump(mode="json"),
                "data": command.model_dump(mode="json"),
            }
            path = "/Relay/Lease"
            with backend_exchange(
                CONFIG.frontend.backend.http_url + path, payload
            ) as received:
                reply = self.http.post(path, json=payload)
                received(reply)
            reply.raise_for_status()
            return fnt.LeaseResult.model_validate(reply.json()["result"])
        except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
            raise OSError("Relay lease service unavailable") from exc

    @staticmethod
    def extend(session, start: float, duration: int):
        session.expires = start + duration
        session.refresh_at = start + min(10, duration / 3)
        session.active = False

    def maintain(self, stop, lock, sessions, drop):
        while not stop.wait(0.15):
            with lock:
                now = monotonic()
                ids = [
                    s.id
                    for s in sessions.values()
                    if s.active and s.refresh_at <= now < s.expires
                ]
            for offset in range(0, len(ids), 128):
                if stop.is_set():
                    return
                batch = ids[offset : offset + 128]
                start = monotonic()
                try:
                    result = self.send(fnt.LeaseCommand(action="renew", sessions=batch))
                except OSError:
                    break
                with lock:
                    for sid in batch:
                        session = sessions.get(sid)
                        if not session or session.refresh_at > start:
                            continue
                        duration = result.durations.get(sid)
                        if duration and session.expires > monotonic():
                            self.extend(session, start, duration)
                        else:
                            drop(session)

    def release(self, ids: list[str]):
        for offset in range(0, len(ids), 128):
            try:
                self.send(
                    fnt.LeaseCommand(
                        action="close", sessions=ids[offset : offset + 128]
                    )
                )
            except OSError:
                break  # Backend TTL also reclaims abandoned leases.
