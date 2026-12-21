import re

from core.contracts.gateway import Response

from .resources import _BINARY, _HEADER_BUDGET, _NEWS, _RSS, _spec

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


def lookup(resource):
    name = {"playlists.xml": "playlists.szxml", "variants.xml": "variants.szxml"}.get(
        resource, resource
    )
    if resource.endswith(".txt"):
        name = resource[:-4] + ".sztxt"
    media = _spec(name)[2]
    source = name.replace(".sz", ".") if media == _BINARY else None
    return name, source or (_NEWS if _RSS.fullmatch(name) else name)


def prepare(result):
    name = result.resource
    limit, max_plain, media = _spec(name)
    source = media == _BINARY
    if result.selected:
        mode = "source" if source and result.selected != name else "published"
        body = result.body
    elif result.cvars:
        body = _datapatch(result.cvars)
        mode = "generated"
    else:
        body = _DEFAULTS.get(_NEWS if _RSS.fullmatch(name) else name)
        mode = "source" if source else "default"
    if body is None:
        return Response(status=404)
    if len(body) > (
        max_plain if mode in {"source", "generated"} else limit - _HEADER_BUDGET
    ):
        return Response(status=503)
    return Response(
        body=body,
        headers={
            "X-UniSpy-Resource": name,
            "X-UniSpy-Encoding": mode,
            "Content-Type": media,
            "Cache-Control": "no-cache",
        },
    )
