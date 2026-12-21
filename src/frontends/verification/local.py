"""Read only credentials provisioned on this player's machine."""

import json
from core.settings import CONFIG_DIR
from pathlib import Path
from collections import OrderedDict
from threading import Lock

_recent: OrderedDict[tuple[str, str], str] = OrderedDict()
_lock = Lock()


def remember(service: str, account: str, value: str) -> None:
    if not account or not value:
        return
    with _lock:
        key = (service, account)
        _recent[key] = value
        _recent.move_to_end(key)
        if len(_recent) > 512:
            _recent.popitem(last=False)


def credential(service: str, account: str) -> str:
    from core.configs import CONFIG

    if (
        CONFIG.client
        and CONFIG.frontend.deployment == "shared"
        and service not in ("partner", "partner_grant")
    ):
        return ""
    with _lock:
        known = _recent.get((service, account))
        if known:
            return known
    if CONFIG.client and CONFIG.frontend.deployment == "shared":
        return ""
    path = Path(CONFIG_DIR).parent / "credentials" / "player" / "protocols.json"
    if not path.is_file():
        return ""
    try:
        records = json.loads(path.read_bytes())
        value = records.get(service, {}).get(account, "")
        if isinstance(value, str):
            return value
    except (OSError, ValueError, AttributeError):
        pass
    raise ValueError("Invalid local player credentials") from None
