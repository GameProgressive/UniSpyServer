"""Opt-in, backend-only UniSpyNet game code verification."""

import secrets
from uuid import UUID

import httpx

from core.configs import CONFIG, AuthenticationConfig

from .frontend_auth import subject
from . import deployment, client_sessions

PREFIX = "!unispy-totp!"


def marker(account: str) -> str:
    # This deliberately cannot match the game protocol's MD5 or PBKDF2 format.
    return PREFIX + str(UUID(account)) + ":" + secrets.token_hex(24)


def settings() -> AuthenticationConfig:
    return CONFIG.private.authentication if CONFIG.private else AuthenticationConfig()


def remote() -> bool:
    return settings().mode == "unispynet"


def allows_password(password: str) -> bool:
    return bool(password) and not remote() and not password.startswith(PREFIX)


def redeem(
    identity: str,
    kind: str,
    proof: str,
    stored: str = "",
    *,
    create_session: bool = True,
) -> dict | None:
    config = settings()
    if config.mode != "unispynet" or (stored and not stored.startswith(PREFIX)):
        return None
    try:
        account = str(UUID(stored[len(PREFIX) :].split(":", 1)[0])) if stored else None
        payload = {"username": identity, "account": account or subject()}
        if kind != "code" or not proof:
            return None
        payload["code"] = proof
        state = client_sessions.current.get()
        if not state or not isinstance(
            deployment.provider, deployment.UniSpyNetAuthentication
        ):
            return None
        info = state["info"]
        payload.update(
            create_session=create_session,
            login_request_id=info["login_request_id"],
            frontend_token=info["frontend_token"],
            listener_id=info["server_id"],
            connection_id=info["connection_id"],
            game=state["game"],
            service=state["service"],
        )
        try:
            data = deployment.provider.post(
                "auth/game", payload, deployment.provider.refresh()
            )
        except (httpx.TimeoutException, httpx.NetworkError):
            if not create_session:
                raise
            data = deployment.provider.post(
                "auth/game", payload, deployment.provider.refresh()
            )
        if create_session:
            state["remote"] = data
        returned = str(UUID(data["account_id"]))
        if subject() is not None and subject() != returned:
            return None
        if account and account != returned and data.get("legacy_account_id") != account:
            return None
        if not isinstance(data["username"], str) or not data["username"]:
            return None
        return {
            key: value
            for key, value in data.items()
            if not key.startswith("client_session_")
        }
    except (ValueError, OSError, KeyError, TypeError, AttributeError, httpx.HTTPError):
        return None


def matches_marker(stored: str) -> bool:
    state = client_sessions.current.get()
    return bool(
        remote()
        and state
        and state.get("user")
        and stored
        and stored.startswith(PREFIX + str(state["user"]) + ":")
    )
