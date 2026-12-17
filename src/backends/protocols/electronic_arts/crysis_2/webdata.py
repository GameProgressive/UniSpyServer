"""Manifest-limited Crysis 2 PC resources and operator-supplied overrides."""

from core.settings import runtime_options
import re

from sqlalchemy.orm import Session

from core.contracts.electronic_arts.resources import (
    _BINARY,
    _HEADER_BUDGET,
    _NEWS,
    _RSS,
    _spec,
)
from core.contracts.electronic_arts.crysis_2_results import Crysis2Result

from . import data as storage

_DEFAULTS = {
    _NEWS: b'<feed xmlns="http://www.w3.org/2005/Atom"><entry>'
    b"<title>Welcome to UniSpy</title><summary>Browse multiplayer servers or try Quick Match.</summary>"
    b"</entry></feed>",
    "permissions.xml": b"<permissions>"
    + b"".join(
        f'<config name="post-{name}" value="1" />'.encode()
        for name in (
            "accounts",
            "stats-logs",
            "player-stats",
            "remote-player-stats",
            "anti-cheat-logs",
            "connectivity-event-logs",
        )
    )
    + b"</permissions>",
    "playlists.szxml": b"<PlaylistRSS/>",
    "variants.szxml": b"<VariantsRSS/>",
}


def _datapatch(config: str) -> bytes:
    fields = ['<datapatch patchid="1">\n  <cvarpatch>\n']
    for entry in config.split(","):
        if not entry.strip():
            continue
        name, _, value = entry.partition("=")
        name, value = name.strip(), value.strip()
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or not value:
            raise ValueError("Invalid datapatch entry")
        escaped = (
            value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )
        fields.append(f'    <cvar name="{name}" value="{escaped}"/>\n')
    fields.append("  </cvarpatch>\n</datapatch>\n")
    return "".join(fields).encode()


def _resolve(
    db: Session,
    name: str,
    source: str | None,
) -> tuple[bytes | None, str]:
    # Bound the catalogue and load only the requested aliases in one snapshot.
    rows = storage.select_crysis2_webdata(
        db,
        {
            "name": name,
            "alternative": source or (_NEWS if _RSS.fullmatch(name) else name),
        },
    ).all()
    if len(rows) > 64:
        raise ValueError("Too many published resources")
    items = {key: bytes(value) for key, value in rows if value is not None}
    if len(items) > 1 and source:
        raise ValueError("Duplicate source and packed versions")
    if not items:
        config = runtime_options.get("UNISPY_CRYSIS2_DATAPATCH_CVARS", "").strip()
        if name == "datapatch.szxml" and config:
            plain = _datapatch(config)
            return plain, "generated"
        return _DEFAULTS.get(
            _NEWS if _RSS.fullmatch(name) else name
        ), "source" if source else "default"
    if source is not None and source in items:
        return items[source], "source"
    return items[name] if name in items else items[_NEWS], "published"


def download(db: Session, resource: str) -> Crysis2Result:
    name = {"playlists.xml": "playlists.szxml", "variants.xml": "variants.szxml"}.get(
        resource, resource
    )
    if resource.endswith(".txt"):
        name = resource[:-4] + ".sztxt"
    try:
        limit, max_plain, media = _spec(name)
    except ValueError:
        return Crysis2Result(status=404)
    source = name.replace(".sz", ".") if media == _BINARY else None
    # The retail client may account for response headers in its download buffer.
    max_body = limit - _HEADER_BUDGET
    try:
        body, mode = _resolve(db, name, source)
    except ValueError:
        return Crysis2Result(status=503)
    if body is None:
        return Crysis2Result(status=404)
    if len(body) > (max_plain if mode in {"source", "generated"} else max_body):
        return Crysis2Result(status=503)
    return Crysis2Result(
        body=body,
        headers={
            "X-UniSpy-Resource": name,
            "X-UniSpy-Encoding": mode,
            "Content-Type": media,
            "Cache-Control": "no-cache",
        },
    )
