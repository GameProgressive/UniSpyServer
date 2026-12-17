"""Opt-in, backend-only UniSpyNet game code verification."""

import json
import secrets
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from core import CONFIG_DIR

PREFIX = "!unispy-totp!"


def marker(account: str) -> str:
    # This deliberately cannot match the game protocol's MD5 or PBKDF2 format.
    return PREFIX + str(UUID(account)) + ":" + secrets.token_hex(24)


CONFIG_FILE = CONFIG_DIR.parent / "credentials" / "common" / "game_auth.json"


def settings():
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf8"))
    except FileNotFoundError:
        return {"games": {}}


def configured(game: str) -> bool:
    try:
        games = settings()["games"]
        return not isinstance(games, dict) or game.lower() in games
    except (ValueError, OSError, KeyError, TypeError):
        return True


def redeem(
    game: str, identity: str, kind: str, proof: str, stored: str = "", **challenge
) -> dict | None:
    try:
        config = settings()
        origin = config["origin"]
        key = config["key"]
        if not isinstance(origin, str) or not isinstance(key, str):
            return None
        root = origin.rstrip("/")
        url = urlsplit(root)
        if (
            not url.hostname
            or url.username
            or url.query
            or url.fragment
            or len(key) < 32
        ):
            return None
        if url.scheme != "https" and not (
            url.scheme == "http" and url.hostname in {"127.0.0.1", "localhost", "::1"}
        ):
            return None
        game_id = UUID(config["games"][game.lower()])
        account = str(UUID(stored[len(PREFIX) :].split(":", 1)[0])) if stored else None
        result = httpx.post(
            f"{root}/api/v1/games/{game_id}/authenticate",
            headers={"X-UniSpy-Key": key},
            json=dict(
                identity=identity, kind=kind, proof=proof, account=account, **challenge
            ),
            timeout=5,
            follow_redirects=False,
            trust_env=False,
        )
        if result.status_code != 200:
            return None
        data = result.json()
        if (
            data["service"] != game.partition(":")[0]
            or UUID(data["game_id"]) != game_id
        ):
            return None
        returned = str(UUID(data["account_id"]))
        if account and account != returned:
            return None
        if not data["username"] or (
            kind == "gp-login" and not data.get("server_proof")
        ):
            return None
        return data
    except (ValueError, OSError, KeyError, TypeError, AttributeError, httpx.HTTPError):
        return None
