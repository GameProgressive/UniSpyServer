"""Bounded backend calls. Never replay a potentially mutating POST."""

import json
from uuid import uuid4
from threading import local

import requests

from core.configs import CONFIG
from core.exceptions.general import UniSpyException

from .frontend_token import grant
from .traffic import backend_exchange, _current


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
        client = _current.get()
        original_info = None
        info = {}
        if CONFIG.client:
            session.trust_env = False
            payload = kwargs.get("json")
            if payload is None:
                payload = json.loads(kwargs.pop("data"))
            original_info = payload["info"]
            info = dict(original_info)
            info.update(grant.credentials(url))
            info["connection_id"] = (
                client.connection_id
                if client
                else info.get("connection_id") or str(uuid4())
            )
            info.pop("client_session_id", None)
            info.pop("client_session_token", None)
            # A launch represents one signed-in user. Never cache a token per game.
            with grant.lock:
                if "/services/" not in url or url.endswith("/heartbeat"):
                    info.update(grant.shared)
            info["login_request_id"] = info.get("login_request_id") or str(uuid4())
            data = dict(payload["data"])
            if CONFIG.frontend.backend.secure:
                info["dpop_proof"] = grant.proof(url, info["frontend_token"])
                if data.get("platform_code"):
                    info["authenticator"] = data.pop("platform_code")
                elif (
                    data.get("account_name")
                    and data.get("credential")
                    and data.get("issued_token")
                ):
                    info["authenticator"] = data["credential"]
                    data["credential"] = ""
            if info.get("client_session_id"):
                info.pop("authenticator", None)
            kwargs["json"] = dict(payload, info=info, data=data)
            kwargs["verify"] = grant.verify
        try:
            payload = kwargs.get("json", kwargs.get("data"))
            with backend_exchange(url, payload) as received:
                response = session.post(
                    url,
                    timeout=kwargs.pop("timeout", self.timeout),
                    allow_redirects=False,
                    **kwargs,
                )
                if original_info is not None and response.status_code == 401:
                    with grant.lock:
                        if grant.shared.get("client_session_id") == info.get(
                            "client_session_id"
                        ):
                            grant.shared.clear()
                if (
                    original_info is not None
                    and response.status_code == 200
                    and response.content
                ):
                    result = response.json()
                    if isinstance(result, dict) and "info" in result:
                        credentials = result["info"] or {}
                        if "client_session_id" in credentials:
                            issued = {
                                key: credentials[key]
                                for key in ("client_session_id", "client_session_token")
                            }
                            with grant.lock:
                                if (
                                    grant.shared
                                    and grant.shared["client_session_id"]
                                    != issued["client_session_id"]
                                ):
                                    raise UniSpyException(
                                        "Switch users by restarting the Frontend"
                                    )
                                grant.shared = issued
                        elif credentials.get("closed"):
                            with grant.lock:
                                grant.shared.clear()
                received(response)
                return response
        except requests.RequestException as exc:
            self.close()
            raise UniSpyException(
                f"Backend request failed ({type(exc).__name__})"
            ) from exc

    def post_json(self, url, **kwargs):
        response = self.post(url, **kwargs)
        try:
            return response.status_code, response.json()
        except ValueError as exc:
            raise UniSpyException(
                f"Invalid backend JSON (HTTP {response.status_code})"
            ) from exc


backend = BackendClient()
