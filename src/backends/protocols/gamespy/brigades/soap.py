"""GameSpy Brigades action validation and business results."""

from datetime import UTC, datetime

import core.contracts.gamespy.brigades_requests as fnt
from core.contracts.gamespy.brigades_results import LISTS
from core.contracts.gamespy.brigades_results import BrigadesResult
from core.contracts.soap import scalar

ACTIONS = set(LISTS) | {
    "BrigadeUpdate",
    "BrigadeDisband",
    "BrigadeByIDGet",
    "BrigadeMemberPerformAction",
    "RoleUpdate",
    "RoleRemove",
    "RoleEntitlementUpdate",
    "RoleEntitlementRemove",
    "BrigadeLogoUpdate",
    "BrigadeMessageSend",
    "BrigadeMemberMessageSend",
    "BrigadeMemberUpdate",
    "BrigadeMemberPromoteLeader",
    "BrigadeMemberEmailAndNickUpdate",
}

_MESSAGES = {
    4: "Brigade name already exists",
    5: "Brigade tag already exists",
    6: "Object not found",
    7: "Brigade name is immutable",
    8: "Game ID is immutable",
    9: "Brigade is invite only",
    10: "Member has not requested to join",
    11: "Brigade member not found",
    12: "Brigade is full",
    13: "Maximum brigade memberships reached",
    14: "Requestor is not in the same brigade",
    15: "Brigade member has already been removed",
    16: "Requestor is not active in the brigade",
    17: "Leader cannot be removed",
    19: "Entitlement is configured on the role",
    20: "Profile is not brigade leader",
    21: "Role is a protected game role",
    22: "No permission for action",
    29: "Action is not valid",
    30: "Match not found",
    31: "Search criteria not met",
    32: "Unexpected search criteria",
    33: "Wrong search criteria data type",
}


class Rejected(Exception):
    def __init__(self, code: int):
        super().__init__(_MESSAGES[code])
        self.code = code


def parse(request: fnt.BrigadesRequest, soap_action: str) -> str:
    root = request.command.command_name
    expected = soap_action.strip().strip('"').split("/")[-1]
    if root not in ACTIONS or (expected and expected != root):
        raise ValueError
    return root


def string(node: dict, key: str, default: str | None = None, maxlen: int = 2048) -> str:
    if default is not None and key not in node:
        return default
    value = scalar(node, key)
    if len(value) > maxlen or (not value and default is None):
        raise ValueError
    return value


def number(node: dict, key: str, default: int | None = None) -> int:
    value = node.get(key, default)
    if type(value) is not int:
        raise ValueError("Missing integer")
    return value


def _values(row: dict) -> dict:
    return {
        name: value.astimezone(UTC).isoformat(timespec="seconds")
        if isinstance(value, datetime)
        else _values(value)
        if isinstance(value, dict)
        else value
        for name, value in row.items()
    }


def response(
    action: str,
    rows: list[dict] | None = None,
    *,
    status: int = 0,
    code: int = 0,
    message: str = "Success",
) -> BrigadesResult:
    return BrigadesResult(
        command_name=action,
        status_code=status,
        code=code,
        message=message,
        rows=[_values(row) for row in rows or []],
    )
