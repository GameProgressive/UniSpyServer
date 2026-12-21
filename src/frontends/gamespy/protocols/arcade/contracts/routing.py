import re
from urllib.parse import urlencode

from frontends.gamespy.library.gp_tickets import is_ticket

from ...patch_tracking.contracts.wire import download_response
from . import documents, media
from . import services as catalog
from .pages import ArcadeResult, Lookup, Page, Params, number, plain, redirect


def search_form(request: Page, host: str) -> ArcadeResult:
    if host != "arena.gamespy.com":
        return ArcadeResult(status=404 if host else 400)
    if request.size > 65536:
        return ArcadeResult(status=413)
    fields = request.search
    term = fields["googlesearchtext"].strip()
    if not term:
        return ArcadeResult(status=400)
    encoded = urlencode(
        {
            "googleSearchText": term,
            "googleSearchIn": fields.get("googlesearchin", "allgames"),
            "page": fields.get("googlesearchpage", "0"),
        }
    )
    return redirect("/search/search_result.aspx?" + encoded)


def sdk(fetch: Lookup, request: Page, host: str) -> ArcadeResult:
    fields = request.pairs
    if len(fields) > 2:
        return ArcadeResult(status=400)
    p = dict(fields)
    if len(p) != 2:
        return ArcadeResult(status=400)
    if request.path.lower() == "/ladderstats.sdk" and p.get("action") == "COUNT":
        ladders = [number(p["ladderid"])]
        profile = None
    elif request.path.lower() == "/ladderrank.sdk" and "profileid" in p:
        ladders = [number(item) for item in p["ladderid"].split(",")]
        profile = number(p["profileid"])
        if len(ladders) != 2 or not 1 <= profile < 2**31:
            return ArcadeResult(status=400)
    else:
        return ArcadeResult(status=400)
    if 0 in ladders:
        return ArcadeResult(status=400)
    result = fetch("standings", ids=ladders, profile=profile, host=host)
    result.headers = {
        "content-type": "text/plain; charset=us-ascii",
        "cache-control": "no-store",
    }
    return result


def _features(fetch: Lookup, p: Params) -> ArcadeResult:
    result = fetch(
        "features",
        owner=number(p["userid"]),
        servers=number(p.get("gameservers", "0"), bits=8) == 1,
    )
    result.headers = {
        "content-type": "text/xml; charset=utf-8",
        "cache-control": "no-cache",
    }
    return result


def dispatch(fetch: Lookup, request: Page) -> ArcadeResult:
    path = request.path
    headers = {k.lower(): v for k, v in request.headers.items()}
    host = re.sub(r":\d+$", "", headers.get("host", "").strip().lower()).rstrip(".")
    mime = headers.get("content-type", "")
    params = request.params
    if path == "/GetPlayerLadderRatings.aspx":
        ticket = params.get("gp", "")
        result = (
            ArcadeResult(status=401)
            if ticket and not is_ticket(ticket)
            else fetch("ratings", host=host, grant=ticket)
        )
        result.headers = {
            "content-type": "text/plain; charset=utf-8",
            "cache-control": "no-store",
        }
        return result
    if path.startswith("/software/imglib/"):
        return media.serve(fetch, request, params, mime)
    if path == "/crashupload.aspx":
        if request.method != "POST":
            return ArcadeResult(status=405, headers={"allow": "POST"})
        result = fetch("crash", body=request.body, media_type=mime, params=params)
        if result.status == 200:
            result.catalog = {"close": True}
            result.headers["cache-control"] = "no-cache"
        return result
    if request.method == "POST" and path in {"/search/", "/search/search_result.aspx"}:
        return search_form(request, host)
    if request.method not in {"GET", "HEAD"}:
        return ArcadeResult(status=405, headers={"allow": "GET, HEAD"})
    if path.startswith("/software/services/"):
        return catalog.serve(fetch, request, params)
    if path == "/software/downtime.txt":
        return plain("_")
    if path == "/users/features.asmx/GetFeatures":
        return _features(fetch, params)
    if path == "/software/chatclubs/club.aspx":
        result = fetch("club")
        if result.catalog and result.catalog.get("room") == "password":
            result.catalog["token"] = (result.room_token or b"").decode("ascii")
        result.headers["content-type"] = "text/plain; charset=Windows-1252"
        return result
    if path == "/ws/search":
        if host != "gws.ign.com":
            return ArcadeResult(status=404 if host else 400)
        return catalog.search(fetch, params)
    if path == "/dlfileraw.asp":
        result = fetch(
            "download",
            file_id=request.download_id,
            game=params.get("gamename", "").strip().lower(),
        )
        return ArcadeResult.model_validate(
            download_response(result.download, True), from_attributes=True
        )
    if path == "/download.aspx":
        return documents.download(fetch, params)
    if path in {"/demospy/rpatch.asp", "/demospy/upatch.asp"}:
        if fetch("authorize").status != 200:
            return ArcadeResult(status=403)
        file_id = number(params["file"], signed=True)
        return redirect(f"http://www.fileplanet.com/download.aspx?f={file_id}")
    if path == "/launchgame.aspx":
        number(params["f"], signed=True)
        return ArcadeResult(status=404)
    if re.fullmatch(r"[a-z0-9-]+\.arenasdk\.gamespy\.com", host):
        return sdk(fetch, request, host)
    return documents.serve(fetch, request, host, params)
