"""Bounded evaluator for server list expressions. No SQL or Python evaluation."""

import operator
import re
from collections.abc import Callable
from fnmatch import fnmatchcase

from core.contracts.server_browser.v2.exceptions import SBException

Predicate = Callable[[dict[str, str]], bool]
_TOKEN = re.compile(
    r"""'(?:''|[^'])*'|"(?:""|[^"])*"|[\w.-]+|<=|>=|!=|<>|==|[()=><&]"""
)
_OPS = {
    "=": operator.eq,
    "==": operator.eq,
    "!=": operator.ne,
    "<>": operator.ne,
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
}


def _comparison(field: str, op: str, value: str, mask: int | None) -> Predicate:
    if op not in _OPS and op != "like":
        raise SBException("Unsupported server comparison")
    quoted = value.startswith(("'", '"'))
    if quoted:
        value = value[1:-1].replace(value[0] * 2, value[0])
    if op == "like":
        pattern = (
            value.casefold()
            .replace("[", "[[]")
            .replace("*", "[*]")
            .replace("?", "[?]")
            .replace("%", "*")
            .replace("_", "?")
        )
        return lambda row: fnmatchcase(row.get(field, "").casefold(), pattern)
    compare = _OPS[op]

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


def compile_filter(expression: str | None) -> Predicate:
    if not expression or not expression.strip():
        return lambda row: True
    if len(expression) > 2048:
        raise SBException("Server filter too long")
    tokens = []
    pos = 0
    while pos < len(expression):
        if expression[pos].isspace():
            pos += 1
            continue
        token = _TOKEN.match(expression, pos)
        if not token or len(tokens) >= 128:
            raise SBException("Invalid server filter")
        tokens.append(token.group())
        pos = token.end()
    tokens.reverse()

    def take() -> str:
        if not tokens:
            raise SBException("Incomplete server filter")
        return tokens.pop()

    def atom() -> Predicate:
        key = take().lower()
        if key == "(":
            nested = disjunction()
            if take() != ")":
                raise SBException("Unclosed server filter")
            return nested
        op = take().lower()
        mask = None
        if op == "&":
            raw = take()
            if not raw.isascii() or not raw.isdecimal():
                raise SBException("Invalid server mask")
            mask = int(raw)
            op = take().lower()
        return _comparison(key, op, take(), mask)

    def conjunction() -> Predicate:
        parts = [atom()]
        while tokens and tokens[-1].lower() == "and":
            take()
            parts.append(atom())
        return lambda row: all(part(row) for part in parts)

    def disjunction() -> Predicate:
        parts = [conjunction()]
        while tokens and tokens[-1].lower() == "or":
            take()
            parts.append(conjunction())
        return lambda row: any(part(row) for part in parts)

    predicate = disjunction()
    if tokens:
        raise SBException("Trailing server filter fields")
    return predicate
