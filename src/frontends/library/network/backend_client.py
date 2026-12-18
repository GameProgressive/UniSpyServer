"""Bounded backend calls. Never replay a potentially mutating POST."""

from threading import local

import requests

from core.configs import CONFIG
from core.exceptions.general import UniSpyException

from ..recorder import recorder
from .frontend_token import grant


class BackendClient:
    def __init__(self, timeout=(3, 10)):
        self.timeout = timeout
        self._local = local()

    def close(self):
        session = getattr(self._local, "session", None)
        if session is not None:
            session.close()
            del self._local.session

    def post(self, url, **kwargs) -> requests.Response:
        if not hasattr(self._local, "session"):
            self._local.session = requests.Session()
        session = self._local.session
        session.cookies.clear()
        if CONFIG.client and CONFIG.frontend.backend.secure:
            session.trust_env = False
            kwargs["headers"] = grant.headers(url, kwargs.get("headers"))
            kwargs["verify"] = grant.verify
        try:
            recorder.event("backend_request", payload=kwargs.get("json"))
            response = session.post(
                url,
                timeout=kwargs.pop("timeout", self.timeout),
                allow_redirects=False,
                **kwargs,
            )
            recorder.event("backend_status", status=response.status_code)
            return response
        except requests.RequestException as exc:
            self.close()
            raise UniSpyException(
                f"Backend request failed ({type(exc).__name__})"
            ) from exc

    def post_json(self, url, **kwargs):
        response = self.post(url, **kwargs)
        try:
            result = response.json()
            recorder.event("backend_response", payload=result)
            return response.status_code, result
        except ValueError as exc:
            raise UniSpyException(
                f"Invalid backend JSON (HTTP {response.status_code})"
            ) from exc


backend = BackendClient()
