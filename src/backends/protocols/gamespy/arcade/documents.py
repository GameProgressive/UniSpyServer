"""Host-scoped captures and legacy redirects without outbound web requests."""

import re
from html import escape
from urllib.parse import unquote, urlsplit

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Request, Response

from . import catalog
from .common import Params, content, number, redirect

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


def _stored(db: Session, host: str, path: str, query: str) -> Response | None:
    if "\0" in path or "\0" in query:
        return None
    # Prefer the newest exact capture. Fold IIS case/slash variants only when
    # all candidate bodies match. Keep the raw query byte-for-byte distinct.
    aliases = "." not in path.rstrip("/").split("/")[-1]
    row = db.execute(
        text("""
        WITH latest AS (
            SELECT DISTINCT ON (path) id,path,sha256 FROM gamespy.arcade_documents
            WHERE host=:host AND lower(rtrim(path,'/'))=lower(rtrim(:path,'/'))
              AND md5(query)=md5(:query) AND query=:query
              AND (lower(path)=lower(:path) OR :aliases)
            ORDER BY path,captured_at DESC,id DESC
        ), chosen AS (
            SELECT id FROM latest WHERE path=:path OR (SELECT count(DISTINCT sha256) FROM latest)=1
            ORDER BY (path=:path) DESC,id DESC LIMIT 1
        )
        SELECT body,content_type,cache_control FROM gamespy.arcade_documents JOIN chosen USING(id)
    """),
        {
            "host": host,
            "path": path,
            "query": query,
            "aliases": aliases,
        },
    ).first()
    if not row:
        return None
    body = bytes(row.body)
    if row.content_type.startswith("text/"):
        body = body.replace(b"arcadescript{gsalocal}:", b"arcadescript:")
    return content(body, row.content_type, cache=row.cache_control)


def _target(raw: str, fallback: str) -> Response:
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


def download(db: Session, p: Params) -> Response:
    file_id = number(p["f"], signed=True)
    link = db.scalar(
        text("""
        SELECT m.url FROM gamespy.arcade_file_publications f JOIN gamespy.pt_file_mirrors m
            USING(file_id,gamename) WHERE enabled AND file_id=:file
            ORDER BY lower(gamename),display_order LIMIT 1
    """),
        {"file": file_id},
    )
    if link:
        if urlsplit(link).scheme not in {"http", "https"} or re.search(r"[\r\n]", link):
            return Response(status=503)
        return redirect(link)
    return _stored(db, "www.fileplanet.com", f"/{file_id}/download/", "") or Response(
        status=404
    )


def serve(db: Session, request: Request, host: str, p: Params) -> Response:
    path = request.path.lower()
    if "arcadescript%7bgsalocal%7d:chatclubdlg" in path:
        return redirect("arcadescript:ChatClubDlg")
    if not host:
        return Response(status=400)
    if host in _ID and path == "/linktrack/redirect.aspx":
        return _target(p.get("t", ""), _SUPPORT)
    if host == "launch.gamespyarcade.com" and path == "/software/launch/countgames.js":
        return _counts(db, host, path)
    if host == "arena.gamespy.com" and path in {
        "/search/",
        "/search/search_result.aspx",
    }:
        term = p.get("googlesearchtext", p.get("q", "")).strip()
        if term:
            return _search(db, host, path, term, p)
    hosts = [host]
    if host.removeprefix("www.") in {
        "gamespyarcade.com",
        "gamespyservers.com",
        "gamespyid.com",
        "fileplanet.com",
    }:
        hosts.append(host[4:] if host.startswith("www.") else "www." + host)
    for candidate in hosts:
        document = _stored(db, candidate, request.path, request.query)
        if not document and request.query:
            document = _stored(db, candidate, request.path, "")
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
            return _stored(db, host, alias, "") or Response(status=404)
        if host in _SERVERS and path in {
            "/aspcommon/htmlcommon/_css/imprint.css",
            "/aspcommon/htmlcommon/_css/medium_rectangle.css",
        }:
            return _stored(db, "www.gamespyarcade.com", path, "") or Response(
                status=404
            )
    if host in _ARCADE:
        if path == "/software/gamenews.asp":
            if "game" not in p:
                return redirect(_DAILY)
            nib = catalog.news_id(db, p["game"])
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
                db, host, "/software/support/help/voicechat.shtml", ""
            ) or Response(status=404)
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
        return Response(status=204)
    if host in _SERVERS and path == "/check.aspx":
        return content(
            b"serverAuthed = false;\r\n", "text/javascript; charset=Windows-1252"
        )
    return Response(status=404)


def _counts(db: Session, host: str, path: str) -> Response:
    template = _stored(db, host, path, "")
    if not template:
        return Response(status=503)
    # The QR registry stores both numeric strings and JSON numbers.
    rows = db.execute(
        text("""
        SELECT lower(game_name) AS game,sum((data->>'numplayers')::bigint) AS players
        FROM gamespy.game_server_caches q WHERE available
          AND update_time>=now()-interval '5 days'
          AND (data->>'numplayers') ~ '^[0-9]{1,9}$'
          AND EXISTS (SELECT 1 FROM gamespy.games g WHERE g.game_name=q.game_name AND NOT g.disabled)
        GROUP BY lower(game_name)
    """)
    )
    counts = {row.game.encode(): str(row.players).encode() for row in rows}
    body = bytearray()
    for line in template.body.splitlines(keepends=True):
        fields = line.split(b'"', 4)
        end = line.rfind(b"]")
        start = line.rfind(b",", 0, end) + 1
        if len(fields) == 5 and end > start > 0 and line[start:end].isdigit():
            line = line[:start] + counts.get(fields[3].lower(), b"0") + line[end:]
        body.extend(line)
    return content(bytes(body), "text/javascript; charset=Windows-1252")


def _search(db: Session, host: str, path: str, term: str, p: Params) -> Response:
    for route in dict.fromkeys([path, "/search/search_result.aspx", "/search/"]):
        template = _stored(db, host, route, "")
        if template:
            break
    else:
        return Response(status=404)
    fields = {
        "gSearchText": term,
        "gSearchIn": p.get("googlesearchin", "allgames"),
        "gpage": p.get("page", p.get("googlesearchpage", "0")),
    }
    body = template.body
    for key, val in fields.items():
        value = escape(val).encode("ascii", "xmlcharrefreplace")
        tag = f'<input type="hidden" value="" id="{key}" name="{key}" />'.encode()
        body = body.replace(tag, tag.replace(b'value=""', b'value="' + value + b'"'), 1)
        if key == "gSearchText":
            search = b"""<input id="googleSearchText" name="googleSearchText" type="text"  value=''"""
            body = body.replace(search, search[:-1] + value + b"'", 1)
    return content(body, "text/html; charset=Windows-1252")
