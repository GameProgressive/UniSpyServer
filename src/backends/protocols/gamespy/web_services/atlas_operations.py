"""ATLAS integer operations backed by the existing competition counters."""

from dataclasses import dataclass
from math import prod
from xml.etree.ElementTree import Element

from core.contracts.web_services.altas.report import Values

FIELDS = {
    "GAMES": "played",
    "WINS": "wins",
    "LOSSES": "losses",
    "DRAWS": "draws",
    "TIES": "draws",
    "DISCONNECTS": "disconnects",
    "DESYNCS": "desyncs",
}
RESULTS = {
    "Increment": None,
    "WinIncrement": 0,
    "LossIncrement": 1,
    "TieIncrement": 2,
    "DisconnectIncrement": 3,
    "DesyncIncrement": 4,
    "WinStreak": 0,
    "LossStreak": 1,
    "TieStreak": 2,
}
ARITHMETIC = {
    "Replace",
    "Minimum",
    "Maximum",
    "Add",
    "Subtract",
    "Multiply",
    "Divide",
    "Ratio",
}


@dataclass(frozen=True)
class CounterRule:
    scope: str
    field: str
    operation: str
    inputs: tuple[tuple[str, int | str], ...]
    order: int

    def calculate(
        self, current: dict[str, int], keys: Values, outcome: int | None
    ) -> int:
        old = current[self.field]
        args = []
        op = self.operation
        for kind, ref in self.inputs:
            if kind == "field":
                if op in RESULTS:
                    continue
                value = current[str(ref)]
            elif kind == "key":
                if int(ref) not in keys:
                    return old
                value = keys[int(ref)]
            else:
                value = int(ref)
            if type(value) is not int:
                raise ValueError("Expected integer input")
            args.append(value)
        if op in RESULTS:
            if any(value <= 0 for value in args):
                return old
            wanted = RESULTS[op]
            if wanted is not None and outcome is None:
                raise ValueError("Missing relative result")
            if wanted is None or outcome == wanted:
                value = old + 1
            else:
                value = 0 if op.endswith("Streak") else old
        elif op == "Replace":
            value = args[0]
        elif op == "Add":
            value = sum(args)
        elif op == "Subtract":
            value = args[0] - sum(args[1:])
        elif op == "Multiply":
            value = prod(args)
        elif op == "Minimum":
            value = min(args)
        elif op == "Maximum":
            value = max(args)
        else:
            a, b = args
            if not b:
                return old
            value = abs(a) // abs(b) * (-1 if (a < 0) != (b < 0) else 1)
        if not -(2**63) <= value < 2**63:
            raise ValueError("ATLAS counter overflow")
        return value


def compile_counter(rule: Element, stat: dict, stats: dict, keys: dict) -> CounterRule:
    op = rule.attrib["operation"]
    scope = stat["scope"]
    field = FIELDS.get(stat["name"].upper())
    if (
        not field
        or scope not in ("Player", "Team", "Game")
        or stat["type"] not in ("int", "int64", "long")
        or op not in RESULTS
        and op not in ARITHMETIC
    ):
        raise ValueError("Unsupported ATLAS counter")
    inputs = []
    for node in sorted(rule, key=lambda n: int(n.get("processOrder", "0"))):
        if node.tag == "InputStat":
            source = stats[node.attrib["statId"]]
            if source["scope"] == "Static":
                inputs.append(("constant", int(source["defaultValue"])))
            elif (
                source["scope"] == scope and source["categoryId"] == stat["categoryId"]
            ):
                inputs.append(("field", FIELDS[source["name"].upper()]))
            else:
                raise ValueError("Unsupported counter reference")
        elif node.tag == "InputConstant":
            inputs.append(("constant", int(node.attrib["value"])))
        elif node.tag == "InputKey":
            ref = node.attrib["keyId"]
            if ref not in keys or (op in RESULTS and keys[ref]["type"] != "byte"):
                raise ValueError("Invalid counter key")
            inputs.append(("key", int(ref)))
        elif node.tag != "OutputStat":
            raise ValueError("Unknown counter input")
    if (
        len(inputs) > 64
        or (op in ARITHMETIC and not inputs)
        or (op == "Replace" and len(inputs) != 1)
        or (op in ("Divide", "Ratio") and len(inputs) != 2)
    ):
        raise ValueError("Invalid ATLAS input count")
    return CounterRule(
        scope, field, op, tuple(inputs), int(stat.get("processOrder", "0"))
    )
