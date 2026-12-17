"""Compile operator-owned ATLAS v3 StandardELO rules into scoring policies."""

from dataclasses import dataclass, replace
from pathlib import Path
from xml.etree import ElementTree as ET

from core.contracts.web_services.altas.report import Report
from core.settings import runtime_options

from .atlas_operations import CounterRule, compile_counter


@dataclass(frozen=True)
class Policy:
    category: str = "Overall"
    k: float = 32
    scale: float = 400
    provisional: float | None = None
    games: int = 10
    initial: int = 1000
    team_size: int | None = None
    derive: bool = False
    placement: int | None = None
    qualifiers: tuple[int, ...] = ()
    game_scope: bool = False

    counters: tuple[CounterRule, ...] = ()
    elo: bool = True

    def factor(self, played: int) -> float:
        return (
            self.provisional
            if self.provisional is not None and played < self.games
            else self.k
        )

    def enabled(self, report: Report) -> bool:
        flags = set()
        for player in report.players.values():
            values = report.values if self.game_scope else player.values
            flag = True
            for key in self.qualifiers:
                value = values.get(key, 0)
                if type(value) is not int or not -128 <= value <= 127:
                    raise ValueError("Invalid Elo qualifier")
                flag &= value > 0
            flags.add(flag)
        if len(flags) != 1:
            raise ValueError("Inconsistent Elo qualifiers")
        return flags.pop()


def parse(xml: str, title: str, version: int) -> list[Policy]:
    if "<!" in xml or len(xml) > 2**20:
        raise ValueError("Invalid ATLAS XML")
    root = ET.fromstring(xml)
    if root.tag != "Atlas" or len(root.findall("Ruleset")) != 1:
        raise ValueError("Expected one ATLAS ruleset")
    rules = root.findall("Ruleset")[0]
    if (
        rules.get("xmlSchemaVersion") != "3"
        or int(rules.attrib["version"]) != version
        or rules.get("gameName", title) != title
    ):
        raise ValueError("Mismatched ATLAS ruleset")

    def index(tag):
        items = rules.findall(tag)
        by_id = {item.attrib["id"]: item.attrib for item in items}
        if len(items) != len(by_id):
            raise ValueError("Duplicate ATLAS id")
        return by_id

    categories, stats, keys = index("Category"), index("Stat"), index("Key")
    result: list[Policy] = []
    counters: dict[str, list[CounterRule]] = {}
    for rule in rules.findall("Rule"):
        output = rule.attrib["statId"]
        stat = stats[output]
        category = categories[stat["categoryId"]]["name"]
        if rule.get("operation") != "StandardELO":
            if category not in {"Overall", "Ranked_1v1", "Ranked_2v2"} or [
                x.get("statId") for x in rule.findall("OutputStat")
            ] != [output]:
                raise ValueError("Unsupported counter output")
            counters.setdefault(category, []).append(
                compile_counter(rule, stat, stats, keys)
            )
            continue
        if (
            rule.get("operation") != "StandardELO"
            or stat["scope"] != "Player"
            or stat["type"] != "int"
            or [x.get("statId") for x in rule.findall("OutputStat")] != [output]
            or category not in {"Overall", "Ranked_1v1", "Ranked_2v2"}
            or any(p.category == category for p in result)
        ):
            raise ValueError("Unsupported ATLAS output or operation")
        settings = {}
        qualifiers = []
        placement = None
        count = False
        for item in rule.findall("InputStat"):
            ref = item.attrib["statId"]
            if ref == output:
                continue
            source = stats[ref]
            if source["scope"] == "Player" and source["type"] == "int" and not count:
                count = True
                continue
            name = source["name"]
            if (
                source["scope"] != "Static"
                or name in settings
                or name
                not in {
                    "ELO_K_FACTOR",
                    "ELO_SCALE",
                    "ELO_TEAM_SIZE",
                    "ELO_TEAM_SOURCE",
                    "ELO_QUALIFIER_SCOPE",
                    "ELO_PROVISIONAL_K_FACTOR",
                    "ARENA_PROVISIONAL_STATUS",
                }
            ):
                raise ValueError("Invalid Elo input")
            settings[name] = source["defaultValue"]
        for item in rule.findall("InputKey"):
            ref = item.attrib["keyId"]
            key = keys[ref]
            if not 0 <= int(ref) <= 65535:
                raise ValueError("Invalid key")
            if key["type"] == "byte":
                qualifiers.append(int(ref))
            elif (
                key["name"] == "ARENA_FFA_PLACE"
                and key["type"] == "string"
                and placement is None
            ):
                placement = int(ref)
            else:
                raise ValueError("Unsupported Elo key")

        def positive(name):
            value = float(settings[name])
            if not 0 < value <= 2147483647:
                raise ValueError("Invalid Elo setting")
            return value

        size = int(settings["ELO_TEAM_SIZE"]) if "ELO_TEAM_SIZE" in settings else None
        source_name = settings.get("ELO_TEAM_SOURCE", "Report")
        scope = settings.get("ELO_QUALIFIER_SCOPE", "Player")
        initial = int(stat.get("defaultValue") or 1000)
        games = int(settings.get("ARENA_PROVISIONAL_STATUS", "10"))
        if (
            not -(2**31) <= initial < 2**31
            or games < 0
            or scope not in ("Game", "Player")
            or source_name not in ("Results", "Report")
            or (size is not None and (not 1 <= size <= 32767 or placement is not None))
            or (source_name == "Results" and (size or 0) < 2)
        ):
            raise ValueError("Invalid Elo team or placement settings")
        provisional = (
            positive("ELO_PROVISIONAL_K_FACTOR")
            if count or "ELO_PROVISIONAL_K_FACTOR" in settings
            else None
        )
        result.append(
            Policy(
                category,
                positive("ELO_K_FACTOR"),
                positive("ELO_SCALE"),
                provisional,
                games,
                initial,
                size,
                source_name == "Results",
                placement,
                tuple(qualifiers),
                scope == "Game",
            )
        )
    for name, entries in counters.items():
        if len({(c.scope, c.field) for c in entries}) != len(entries):
            raise ValueError("Duplicate counter output")
        if not any(p.category == name for p in result):
            result.append(Policy(category=name, elo=False))
    result = [
        replace(
            p,
            counters=tuple(sorted(counters.get(p.category, []), key=lambda c: c.order)),
        )
        for p in result
    ]
    if not result:
        raise ValueError("Empty ruleset")
    return sorted(result, key=lambda p: p.category)


def load(game: int, title: str, version: int) -> list[Policy]:
    directory = runtime_options.get("UNISPY_ATLAS_RULES_DIRECTORY")
    if not directory:
        return []
    path = Path(directory) / f"{game}-{version}.xml"
    try:
        if not path.exists():
            return []
        with path.open(encoding="utf-8") as stream:
            return parse(stream.read(2**20 + 1), title, version)
    except (ET.ParseError, OSError, KeyError, OverflowError) as exc:
        raise ValueError("Invalid ATLAS ruleset") from exc
