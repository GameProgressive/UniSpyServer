"""Manifest-limited Crysis 2 PC resources and operator-supplied overrides."""

import os
import re
from xml.etree import ElementTree

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Response

from . import codec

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
    "playlists.szxml": codec.protect(b"<PlaylistRSS/>"),
    "variants.szxml": codec.protect(b"<VariantsRSS/>"),
}


def _material(target: str) -> tuple[bytes, bytes]:
    if target not in _PRIVATE:
        return b"", b""
    prefix = "UNISPY_CRYSIS2_" + _PRIVATE[target]
    key = bytes.fromhex(os.getenv(prefix + "_KEY_HEX", ""))
    salt = bytes.fromhex(os.getenv(prefix + "_SALT_HEX", ""))
    if len(key) != 37 or len(salt) != 37:
        raise ValueError("Invalid resource settings")
    return key, salt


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


def _validate(name: str, data: bytes) -> None:
    plain = data.decode()
    if "\0" in plain:
        raise ValueError("NUL in resource")
    if _TERMS.fullmatch(name):
        version, _, body = plain.partition("\n")
        match = re.fullmatch(r"VERSION:\s*([0-9]+)\s*", version)
        if not match or not 1 <= int(match[1]) <= 0xFFFFFFFF or not body.strip():
            raise ValueError("Invalid terms")
        return
    if "<!DOCTYPE" in plain:
        raise ValueError("Unexpected document type")
    try:
        root = ElementTree.fromstring(plain)
    except ElementTree.ParseError as exc:
        raise ValueError("Invalid XML") from exc
    expected = _ROOTS.get(name, "feed")
    if root.tag.rsplit("}", 1)[-1] != expected:
        raise ValueError("Invalid root element")
    if expected == "feed":
        # The native menu assumes the first Atom entry can be shown immediately.
        if not len(root) or root[0].tag != _ATOM + "entry":
            raise ValueError("Missing Atom entry")
        fields = {
            node.tag.rsplit("}", 1)[-1]
            for node in root[0]
            if node.text and node.text.strip()
        }
        if not {"title", "summary"} <= fields:
            raise ValueError("Missing Atom fields")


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
    db: Session, name: str, source: str | None, max_plain: int, max_body: int
) -> bytes | None:
    # Bound the catalogue and load only the requested aliases in one snapshot.
    rows = db.execute(
        text("""
        SELECT name, CASE WHEN name IN (:name,:alternative) THEN body END
        FROM ea.crysis2_webdata LIMIT 65
    """),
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
        config = os.getenv("UNISPY_CRYSIS2_DATAPATCH_CVARS", "").strip()
        if name == "datapatch.szxml" and config:
            plain = _datapatch(config)
            _validate(name, plain)
            return codec.protect(plain, *_material(name), level=0)
        return _DEFAULTS.get(_NEWS if _RSS.fullmatch(name) else name)
    if source is not None and source in items:
        plain = items[source]
        if len(plain) > max_plain:
            raise ValueError("Resource exceeds decoded limit")
        _validate(name, plain)
        return codec.protect(plain, *_material(name))
    wire = items[name] if name in items else items[_NEWS]
    if len(wire) > max_body:
        raise ValueError("Resource exceeds wire limit")
    decoded = (
        codec.unprotect(wire, *_material(name), max_plain)
        if source is not None
        else wire
    )
    _validate(name, decoded)
    return wire


def download(db: Session, resource: str) -> Response:
    name = {"playlists.xml": "playlists.szxml", "variants.xml": "variants.szxml"}.get(
        resource, resource
    )
    if resource.endswith(".txt"):
        name = resource[:-4] + ".sztxt"
    try:
        limit, max_plain, media = _spec(name)
    except ValueError:
        return Response(status=404)
    source = name.replace(".sz", ".") if media == _BINARY else None
    # The retail client may account for response headers in its download buffer.
    max_body = limit - _HEADER_BUDGET
    try:
        body = _resolve(db, name, source, max_plain, max_body)
    except ValueError:
        return Response(status=503)
    if body is None:
        return Response(status=404)
    if len(body) > max_body:
        return Response(status=503)
    return Response(
        body=body, headers={"Content-Type": media, "Cache-Control": "no-cache"}
    )
