"""GameSpy SDK geography fields and filters on the player device."""

import operator
from fnmatch import fnmatchcase
from string import ascii_uppercase

from core.contracts.server_browser.v2.base import Comparison

_REGIONS = {
    country: mask
    for codes, mask in (
        ("BI CM CF TD CG GQ RW", 96),
        ("DJ ER ET KE SC SO SH SD TZ UG", 160),
        ("DZ EG LY MA TN", 288),
        ("AO BW BV KM HM LS MG MW MU YT MZ NA RE ZA SZ ZM ZW", 544),
        ("BJ BF CV CI GA GM GH GN GW LR ML MR NE NG ST SN SL TG", 1056),
        (
            "AI AG AW BS BB BM KY CU DM DO GD GP HT JM MQ MS AN PR VC KN LC TT TC VG VI",
            5,
        ),
        ("BZ CR SV GT HN MX NI PA", 9),
        ("CA GL PM US UM", 3),
        ("AR BO BR CL CO EC FK GF GY PY PE GS SR UY VE", 17),
        ("CN HK JP MO MN KP KR TW", 6144),
        ("AS AU CK FJ PF GU KI MH FM NR NC NZ NU NF MP PG PN SB TO TK TV VU WF", 10240),
        ("AF BD BT IO IN MV NP PK LK", 18432),
        ("BN KH CX CC TP ID LA MY MM PW PH SG TH VN", 34816),
        ("EE LV LT", 196608),
        ("AM AZ BY GE KZ KG MD RU TJ TM UA UZ", 327680),
        ("CZ HU PL RO SK", 589824),
        ("BH IR IQ IL JO KW LB OM QA SA SY AE YE", 1114112),
        ("AL BA BG HR CY GR MK MT SI TR YU", 2162688),
        (
            "AD AT BE DK FO FI FR DE GI IS IE IT LI LU MC NL NO PT SM ES SJ SE CH UK VA",
            4259840,
        ),
    )
    for country in codes.split()
}


def fields(code: str) -> dict[str, str]:
    country = "UK" if code == "GB" else code
    return {
        "country": country,
        "region": str(_REGIONS[country]) if country in _REGIONS else "",
    }


def apply_location(servers, *, projected=False):
    for server in servers:
        if server.country_code is None:
            continue
        for key, value in fields(server.country_code).items():
            if projected:
                if key in server.data:
                    server.data[key] = value
            else:
                server.data.pop(key, None)
                if value:
                    server.data[key] = value


def needs_lookup(term: Comparison) -> bool:
    # Unquoted operands can refer to another field rather than a constant.
    if term.literal:
        return False
    if term.value in ("region", "country"):
        return True
    return term.field in ("region", "country") and not term.value.isdecimal()


def lookup(terms):
    if not any(isinstance(t, Comparison) and needs_lookup(t) for t in terms):
        return {}
    return {
        code: fields(code)
        for code in (a + b for a in ascii_uppercase for b in ascii_uppercase)
    } | {"": fields("")}


def prepare(term: Comparison) -> Comparison:
    if term.field not in ("region", "country") or needs_lookup(term):
        return term

    def matches(code):
        left = fields(code)[term.field]
        if term.op == "like":
            return fnmatchcase(left.casefold(), term.value)
        if term.mask is not None:
            if not left.isdecimal():
                return False
            left = str(int(left) & term.mask)
        compare = getattr(operator, term.op)
        try:
            return compare(float(left), float(term.value))
        except ValueError:
            return compare(left.casefold(), term.value.casefold())

    # Unknown countries follow the default outcome, including negated filters.
    codes = (
        _REGIONS.keys() | {"GB"}
        if term.field == "region"
        else {a + b for a in ascii_uppercase for b in ascii_uppercase}
    )
    term.exclude_countries = matches("")
    term.countries = sorted(
        code for code in codes if matches(code) != term.exclude_countries
    )
    return term
