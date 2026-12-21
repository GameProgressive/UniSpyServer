"""Bounded evaluator for server list expressions. No SQL or Python evaluation."""

import operator
import re

from core.contracts.server_browser.v2.base import Comparison, Condition
from core.contracts.server_browser.v2.exceptions import SBException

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


def _comparison(field: str, op: str, value: str, mask: int | None) -> list[Condition]:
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
        return [Comparison(field=field, op="like", value=pattern, literal=True)]
    return [
        Comparison(
            field=field, op=_OPS[op].__name__, value=value, literal=quoted, mask=mask
        )
    ]


def parse_filter(expression: str | None) -> list[Condition]:
    if not expression or not expression.strip():
        return []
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

    def atom() -> list[Condition]:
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

    def conjunction() -> list[Condition]:
        parts = atom()
        while tokens and tokens[-1].lower() == "and":
            take()
            parts.extend(atom())
            parts.append("and")
        return parts

    def disjunction() -> list[Condition]:
        parts = conjunction()
        while tokens and tokens[-1].lower() == "or":
            take()
            parts.extend(conjunction())
            parts.append("or")
        return parts

    predicate = disjunction()
    if tokens:
        raise SBException("Trailing server filter fields")
    from .geolocation import prepare

    return [
        prepare(term) if isinstance(term, Comparison) else term for term in predicate
    ]
