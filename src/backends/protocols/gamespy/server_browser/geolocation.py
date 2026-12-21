"""Resolve only the ISO country; None preserves advertised metadata when GeoIP is disabled."""

from functools import lru_cache

import maxminddb

from core.configs import CONFIG


@lru_cache(maxsize=1)
def _reader(path: str):
    return maxminddb.open_database(path)


def locate(ip: str) -> str | None:
    path = CONFIG.gamespy.server_browser.geoip_database
    if not path:
        return None
    record = _reader(path).get(ip)
    if isinstance(record, dict):
        country = record.get("country")
        code = country.get("iso_code") if isinstance(country, dict) else None
        code = code or record.get("country_code")
        if isinstance(code, str) and len(code) == 2:
            return code
    return ""
