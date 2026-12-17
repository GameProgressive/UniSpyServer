"""Historical GameSpy SDK region masks, independent of modern continent IDs."""

from functools import lru_cache

import maxminddb

from core.settings import runtime_options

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


@lru_cache(maxsize=1)
def _reader(path: str):
    return maxminddb.open_database(path)


def locate(ip: str, fields: dict[str, str]) -> dict[str, str]:
    path = runtime_options.get("UNISPY_SERVER_BROWSER_GEOIP_DATABASE")
    if not path:
        return fields
    result = fields.copy()
    result.pop("country", None)
    result.pop("region", None)
    record = _reader(path).get(ip)
    if isinstance(record, dict):
        country = record.get("country")
        code = country.get("iso_code") if isinstance(country, dict) else None
        code = code or record.get("country_code")
        if isinstance(code, str) and len(code) == 2:
            code = "UK" if code == "GB" else code
            result["country"] = code
            if code in _REGIONS:
                result["region"] = str(_REGIONS[code])
    return result
