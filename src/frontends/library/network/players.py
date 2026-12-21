"""One credential slot per Personal launch or Shared game connection."""

from threading import Lock


class PlayerContext:
    def __init__(self):
        self._lock = Lock()
        self._generation = 0
        self._closed = False
        self._credentials = {}

    def snapshot(self):
        with self._lock:
            return self._generation, dict(self._credentials)

    def apply(self, generation, result):
        with self._lock:
            if self._closed or generation != self._generation:
                return
            if result.get("closed") or result.get("detached"):
                self._credentials.clear()
            elif result.get("client_session_id"):
                if (
                    self._credentials
                    and self._credentials["client_session_id"]
                    != result["client_session_id"]
                ):
                    raise ValueError("Player changed without logout")
                self._credentials = {
                    name: result[name]
                    for name in ("client_session_id", "client_session_token")
                }
            else:
                return
            self._generation += 1

    def close(self):
        with self._lock:
            self._closed = True
            self._generation += 1
            self._credentials.clear()

    def __bool__(self):
        with self._lock:
            return bool(self._credentials)


def continuation(data):
    """Forward only opaque handoff values. The Backend checks prior issuance and scope."""
    attrs = data.get("attributes") or {}
    for candidate in (
        data.get("auth_token"),
        data.get("login_ticket"),
        data.get("ticket"),
        attrs.get("LKEY"),
        attrs.get("lkey"),
    ):
        if isinstance(candidate, str) and 16 <= len(candidate) <= 512:
            return candidate
    return None
