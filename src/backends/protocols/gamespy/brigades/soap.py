"""GameSpy Brigades action validation and business results."""

from datetime import datetime

from core.contracts.gamespy.brigades_results import BrigadesResult


class Rejected(Exception):
    def __init__(self, outcome: str):
        super().__init__(outcome)
        self.outcome = outcome


def string(node: dict, key: str, default: str | None = None, maxlen: int = 2048) -> str:
    if default is not None and key not in node:
        return default
    value = node.get(key)
    if not isinstance(value, str):
        raise ValueError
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
        name: value.timestamp()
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
    outcome: str = "ok",
) -> BrigadesResult:
    return BrigadesResult(
        command_name=action,
        outcome=outcome,
        rows=[_values(row) for row in rows or []],
    )
