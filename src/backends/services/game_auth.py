"""Opt-in, backend-only UniSpyNet game code verification."""

import secrets
from uuid import UUID

import httpx

from core.configs import CONFIG, AuthenticationConfig

from .frontend_auth import subject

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
    identity: str, kind: str, proof: str, stored: str = "", **challenge
) -> dict | None:
    config = settings()
    if config.mode != "unispynet" or (stored and not stored.startswith(PREFIX)):
        return None
    try:
        account = str(UUID(stored[len(PREFIX) :].split(":", 1)[0])) if stored else None
        payload = {"username": identity, "account": account or subject()}
        if kind == "code":
            payload["code"] = proof
        else:
            payload.update(kind=kind, proof=proof, **challenge)
        result = httpx.post(
            config.origin.rstrip("/") + "/api/v1/auth/game",
            headers={"X-UniSpy-Key": config.backend_key},
            json=payload,
            timeout=config.timeout,
            follow_redirects=False,
            trust_env=False,
        )
        if result.status_code != 200:
            return None
        data = result.json()
        returned = str(UUID(data["account_id"]))
        if subject() is not None and subject() != returned:
            return None
        if account and account != returned and data.get("legacy_account_id") != account:
            return None
        if (
            not isinstance(data["username"], str)
            or not data["username"]
            or (kind == "gp-login" and not data.get("server_proof"))
        ):
            return None
        return data
    except (ValueError, OSError, KeyError, TypeError, AttributeError, httpx.HTTPError):
        return None
