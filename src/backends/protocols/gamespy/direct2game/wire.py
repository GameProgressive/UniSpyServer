"""Direct2Game request validation and structured results."""

from datetime import UTC, datetime
from typing import Any

import core.contracts.gamespy.direct2game_requests as fnt
from core.contracts.gamespy.direct2game_requests import checked, parse_cents
from core.contracts.gamespy.direct2game_results import Direct2GameResult

NAMESPACE = "http://gamespy.net/commerce/2009/02"
SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
PUBLIC = {
    "GetAllItems",
    "GetItemsByCategory",
    "GetItemDetails",
    "GetStoreAvailability",
    "GetStoreExtensionData",
}
ENDPOINTS = {
    "/catalogservice.svc": PUBLIC
    | {"GetDownloadInfo", "GetItemActivationData", "CheckForContentUpdates"},
    "/accountservice.svc": {"GetUserCreditCards"},
    "/purchaseservice.svc": {
        "GetOrderTotal",
        "PlaceOrder",
        "GetPlacedOrder",
        "GetPurchaseHistory",
    },
}
type Order = dict[str, Any]


def parse(request: fnt.Direct2GameRequest) -> str:
    action = request.command.command_name
    header = request.headers.get("soapaction", "").strip().strip('"').rsplit("/", 1)[-1]
    if action not in ENDPOINTS[request.path] or (header and header != action):
        raise ValueError("Invalid action")
    return action


def money(amount: int) -> str:
    return f"{'-' if amount < 0 else ''}{abs(amount) // 100}.{abs(amount) % 100:02}"


def time_string(date: datetime) -> str:
    return date.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def fields(parent: dict, **values: object) -> None:
    parent.update(values)


def add(parent: dict, name: str) -> dict:
    item = {}
    if name in parent:
        previous = parent[name]
        if not isinstance(previous, list):
            previous = parent[name] = [previous]
        previous.append(item)
    else:
        parent[name] = item
    return item


def collection(parent: dict, name: str, count: int) -> dict:
    node = add(parent, name)
    fields(node, count=count)
    return node


def pairs(parent: dict, name: str, values: dict[str, str]) -> None:
    listing = collection(parent, name + "list", len(values))
    for key, value in sorted(values.items()):
        fields(add(listing, name), key=key, value=value)


def reply(
    action: str, data: dict | None = None, code: int = 0, message: str = "Success"
) -> Direct2GameResult:
    return Direct2GameResult(
        command_name=action, code=code, message=message, payload=data or {}
    )


__all__ = [
    "ENDPOINTS",
    "PUBLIC",
    "Order",
    "add",
    "checked",
    "collection",
    "fields",
    "money",
    "pairs",
    "parse",
    "parse_cents",
    "reply",
    "time_string",
]
