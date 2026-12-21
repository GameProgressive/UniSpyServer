"""Bounded evaluator for server list expressions. No SQL or Python evaluation."""

import operator
from collections.abc import Callable
from fnmatch import fnmatchcase

from core.contracts.query_report.game_server_info import GameServerInfo
from core.contracts.server_browser.v2.base import Comparison, Condition
from core.contracts.server_browser.v2.exceptions import SBException

Predicate = Callable[[GameServerInfo], bool]
_OPS = {
    op.__name__: op
    for op in (
        operator.eq,
        operator.ne,
        operator.lt,
        operator.gt,
        operator.le,
        operator.ge,
    )
}


def _comparison(
    item: Comparison, country_fields: dict[str, dict[str, str]]
) -> Predicate:
    countries = frozenset(item.countries or ())
    match = _field_comparison(item)

    def evaluate(server: GameServerInfo) -> bool:
        if item.countries is not None and server.country_code is not None:
            return (server.country_code in countries) != item.exclude_countries
        if country_fields and server.country_code is not None:
            return match(server.data | country_fields.get(server.country_code, {}))
        return match(server.data)

    return evaluate


def _field_comparison(item: Comparison) -> Callable[[dict[str, str]], bool]:
    field, value, mask = item.field, item.value, item.mask
    if item.op == "like":
        return lambda row: fnmatchcase(row.get(field, "").casefold(), value)
    compare = _OPS[item.op]
    quoted = item.literal

    def match(row: dict[str, str]) -> bool:
        left = row.get(field, "")
        right = value if quoted else row.get(value, value)
        if mask is not None:
            try:
                left = str(int(left) & mask)
            except ValueError:
                return False
        try:
            return compare(float(left), float(right))
        except ValueError:
            return compare(left.casefold(), right.casefold())

    return match


def compile_filter(
    conditions: list[Condition], country_fields: dict[str, dict[str, str]]
) -> Predicate:
    if not conditions:
        return lambda row: True
    stack = []
    for term in conditions:
        if isinstance(term, Comparison):
            stack.append(_comparison(term, country_fields))
        else:
            if len(stack) < 2:
                raise SBException("Invalid condition")
            right, left = stack.pop(), stack.pop()
            combine = operator.and_ if term == "and" else operator.or_
            stack.append(lambda row, l=left, r=right, op=combine: op(l(row), r(row)))
    if len(stack) != 1:
        raise SBException("Invalid condition")
    return stack[0]
