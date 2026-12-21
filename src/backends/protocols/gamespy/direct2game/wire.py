from typing import Any

from core.contracts.gamespy.direct2game_requests import checked as checked
from core.contracts.gamespy.direct2game_results import Direct2GameResult

type Order = dict[str, Any]
PUBLIC = {
    "GetAllItems",
    "GetItemsByCategory",
    "GetItemDetails",
    "GetStoreAvailability",
    "GetStoreExtensionData",
}


def reply(
    action: str, data: dict | None = None, code: int = 0, message: str = "Success"
) -> Direct2GameResult:
    return Direct2GameResult(
        command_name=action, code=code, message=message, payload=data or {}
    )
