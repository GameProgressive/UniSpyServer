import re

_ATOM = "{http://www.w3.org/2005/Atom}"
_RSS = re.compile(r"rss-[A-Za-z0-9_-]{1,32}\.xml")
_TERMS = re.compile(r"mycrysistos-[A-Za-z0-9_-]{1,32}\.sztxt")
_XML = "application/xml; charset=utf-8"
_BINARY = "application/octet-stream"
_HEADER_BUDGET = 512
_ROOTS = {
    "permissions.xml": "permissions",
    "playlists.szxml": "PlaylistRSS",
    "variants.szxml": "VariantsRSS",
    "datapatch.szxml": "datapatch",
    "anticheatconfig.szxml": "AntiCheatConfig",
}
_PRIVATE = {"datapatch.szxml": "DATAPATCH", "anticheatconfig.szxml": "ANTICHEAT"}
_NEWS = "rss-English.xml"


def _spec(name: str) -> tuple[int, int, str]:
    """Receive limit including headers, decoded byte limit and content type."""
    if name == "permissions.xml":
        return 2048, 2048, _XML
    if _RSS.fullmatch(name):
        return 4096, 4096, _XML
    if name in ("playlists.szxml", "variants.szxml"):
        return 4096, 40 * 1024, _BINARY
    if name in _PRIVATE:
        return 20000, 1024 * 1024, _BINARY
    if _TERMS.fullmatch(name):
        return 60000, 200 * 1024, _BINARY
    raise ValueError("Unknown resource")
