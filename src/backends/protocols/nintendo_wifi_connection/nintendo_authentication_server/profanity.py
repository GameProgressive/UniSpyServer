"""NAS profanity matching across the six DWC regions."""

from core.settings import runtime_options
from functools import lru_cache
from pathlib import Path

REGIONS = "ACEJKP"


def _normalize(word: str) -> str:
    return "".join(c for c in word.lower() if c.isalnum())


@lru_cache(maxsize=1)
def _terms(configured: str, path: str) -> dict[str, set[str]]:
    groups: dict[str, set[str]] = {r: set() for r in REGIONS}
    if path:
        configured += "\n" + Path(path).read_text(encoding="utf-8")
    for line in configured.splitlines():
        for entry in line.split(","):
            entry = entry.partition("#")[0].strip()
            if not entry:
                continue
            regions, sep, term = entry.partition(":")
            if not sep:
                regions, term = REGIONS, entry
            regions = "".join(regions.upper().split())
            term = _normalize(term)
            if not term or not regions or any(r not in groups for r in regions):
                raise ValueError("Invalid NAS profanity configuration")
            for region in regions:
                groups[region].add(term)
    return groups


def filter_words(words: str, timestamp: str) -> dict[str, str]:
    groups = _terms(
        runtime_options.get("UNISPY_NAS_PROFANITY_TERMS", ""),
        runtime_options.get("UNISPY_NAS_PROFANITY_FILE", ""),
    )
    entries = [_normalize(w) for w in words.split("\t")] if words else []
    flags = {
        f"prwords{region}": "".join(
            "1" if word and any(term in word for term in terms) else "0"
            for word in entries
        )
        for region, terms in groups.items()
    }
    aggregate = "".join(
        "1" if "1" in row else "0" for row in zip(*flags.values(), strict=True)
    )
    return {"prwords": aggregate, "returncd": "000", "datetime": timestamp, **flags}
