from typing import Any

from core.contracts.gamespy.direct2game_requests import MAX_CENTS, MIN_CENTS
from core.contracts.gamespy.direct2game_results import Direct2GameResult

type Order = dict[str, Any]
PUBLIC = {
    "GetAllItems",
    "GetItemsByCategory",
    "GetItemDetails",
    "GetStoreAvailability",
    "GetStoreExtensionData",
}


def checked(cents: int) -> int:
    if not MIN_CENTS <= cents <= MAX_CENTS:
        raise ValueError("Monetary amount out of range")
    return cents


def reply(
    action: str, data: dict | None = None, outcome: str = "ok"
) -> Direct2GameResult:
    return Direct2GameResult(command_name=action, outcome=outcome, payload=data or {})
