import re
from urllib.parse import unquote, urlsplit

from . import services as catalog
from .pages import ArcadeResult, Lookup, Page, Params, content, number, redirect

_ARCADE = {"gamespyarcade.com", "www.gamespyarcade.com"}
_ID = {
    "gamespyid.com",
    "www.gamespyid.com",
    "net.gamespyid.com",
    "login.gamespyid.com",
    "webservices.gamespyid.com",
}
_SERVERS = {"gamespyservers.com", "www.gamespyservers.com"}
_DOMAINS = (
    _ARCADE
    | _ID
    | _SERVERS
    | {
        "fileplanet.com",
        "www.fileplanet.com",
        "arena.gamespy.com",
        "www.gamespyarena.com",
    }
)
_DAILY = "http://www.gamespyarcade.com/software/arcadedaily/"
_SUPPORT = "http://www.gamespyarcade.com/support"


def _stored(fetch: Lookup, host: str, path: str, query: str) -> ArcadeResult | None:
    if "\0" in path or "\0" in query:
        return None
    # Prefer the newest exact capture. Fold IIS case/slash variants only when
    # all candidate bodies match. Keep the raw query byte-for-byte distinct.
    aliases = "." not in path.rstrip("/").split("/")[-1]
    row = fetch(
        "document", host=host, asset_path=path, asset_query=query, aliases=aliases
    )
    if row.status != 200:
        return None
    body = row.body
    if row.media_type.startswith("text/"):
        body = body.replace(b"arcadescript{gsalocal}:", b"arcadescript:")
    return content(body, row.media_type, cache=row.cache)


def _target(raw: str, fallback: str) -> ArcadeResult:
    for _ in range(3):
        if re.search(r"[\x00-\x20\\\x7f]", raw):
            break
        target = urlsplit(raw)
        if (
            target.scheme in {"http", "https"}
            and target.hostname in _DOMAINS
            and not target.username
            and not target.password
        ):
            return redirect(raw)
        raw = unquote(raw)
    return redirect(fallback)


def download(fetch: Lookup, p: Params) -> ArcadeResult:
    file_id = number(p["f"], signed=True)
    link = fetch("publication", file_id=file_id).location
    if link:
        if urlsplit(link).scheme not in {"http", "https"} or re.search(r"[\r\n]", link):
            return ArcadeResult(status=503)
        return redirect(link)
    return _stored(
        fetch, "www.fileplanet.com", f"/{file_id}/download/", ""
    ) or ArcadeResult(status=404)


def serve(fetch: Lookup, request: Page, host: str, p: Params) -> ArcadeResult:
    path = request.path.lower()
    if "arcadescript%7bgsalocal%7d:chatclubdlg" in path:
        return redirect("arcadescript:ChatClubDlg")
    if not host:
        return ArcadeResult(status=400)
    if host in _ID and path == "/linktrack/redirect.aspx":
        return _target(p.get("t", ""), _SUPPORT)
    if host == "launch.gamespyarcade.com" and path == "/software/launch/countgames.js":
        return _counts(fetch, host, path)
    if host == "arena.gamespy.com" and path in {
        "/search/",
        "/search/search_result.aspx",
    }:
        term = p.get("googlesearchtext", p.get("q", "")).strip()
        if term:
            return _search(fetch, host, path, term, p)
    hosts = [host]
    if host.removeprefix("www.") in {
        "gamespyarcade.com",
        "gamespyservers.com",
        "gamespyid.com",
        "fileplanet.com",
    }:
        hosts.append(host[4:] if host.startswith("www.") else "www." + host)
    for candidate in hosts:
        document = _stored(fetch, candidate, request.path, request.query)
        if not document and request.query:
            document = _stored(fetch, candidate, request.path, "")
        if document:
            return document
    if not request.query:
        alias = None
        if host == "arena.gamespy.com":
            alias = {
                "/about/whatis_arena.aspx": "/about/whatisarena/",
                "/events/arena.aspx": "/events/arena/",
            }.get(path)
        if host in _ARCADE and re.fullmatch(r"/images/games/demos/[\w-][\w.-]*", path):
            alias = "/software/images/demos/" + request.path.split("/")[-1]
        if alias:
            return _stored(fetch, host, alias, "") or ArcadeResult(status=404)
        if host in _SERVERS and path in {
            "/aspcommon/htmlcommon/_css/imprint.css",
            "/aspcommon/htmlcommon/_css/medium_rectangle.css",
        }:
            return _stored(fetch, "www.gamespyarcade.com", path, "") or ArcadeResult(
                status=404
            )
    if host in _ARCADE:
        if path == "/software/gamenews.asp":
            if "game" not in p:
                return redirect(_DAILY)
            nib = catalog.news_id(fetch, p["game"])
            if re.fullmatch(r"[\w-]+", nib):
                return redirect(f"http://games.gamespy.com/{nib}/")
        if path == "/software/developers.shtml":
            return redirect(_SUPPORT)
        if path in {
            "/software/register",
            "/software/register/",
            "/software/register/index.html",
        }:
            return redirect("arcadescript:register")
        if (
            path == "/software/software/support/help/voicechat.shtml"
            and not request.query
        ):
            return _stored(
                fetch, host, "/software/support/help/voicechat.shtml", ""
            ) or ArcadeResult(status=404)
    if host in _ID:
        if path == "/arcadelogin.aspx":
            return redirect("arcadescript:register")
        if path == "/arcadesettings.aspx":
            return redirect("arcadescript:settings")
        if path == "/aggrpassthrough.aspx":
            return _target(p.get("r", ""), "http://arena.gamespy.com/")
        if path == "/redir.aspx":
            return _target(p.get("to", ""), _DAILY)
        if path == "/index.aspx":
            return _target(p.get("returl", ""), _DAILY)
    if host == "asp.gamespy.com" and path == "/arcade/gsd.asp":
        return ArcadeResult(status=204)
    if host in _SERVERS and path == "/check.aspx":
        return content(b"", "text/javascript; charset=Windows-1252").model_copy(
            update={"catalog": {"unauthenticated": True}}
        )
    return ArcadeResult(status=404)


def _counts(fetch: Lookup, host: str, path: str) -> ArcadeResult:
    template = _stored(fetch, host, path, "")
    if not template:
        return ArcadeResult(status=503)
    # The QR registry stores both numeric strings and JSON numbers.
    rows = fetch("counts").catalog
    return content(template.body, "text/javascript; charset=Windows-1252").model_copy(
        update={"catalog": {"counts": rows}}
    )


def _search(fetch: Lookup, host: str, path: str, term: str, p: Params) -> ArcadeResult:
    for route in dict.fromkeys([path, "/search/search_result.aspx", "/search/"]):
        template = _stored(fetch, host, route, "")
        if template:
            break
    else:
        return ArcadeResult(status=404)
    fields = {
        "gSearchText": term,
        "gSearchIn": p.get("googlesearchin", "allgames"),
        "gpage": p.get("page", p.get("googlesearchpage", "0")),
    }
    return content(template.body, "text/html; charset=Windows-1252").model_copy(
        update={"catalog": {"inputs": fields}}
    )
