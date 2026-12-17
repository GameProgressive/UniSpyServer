"""Legacy GameSpy Arcade HTTP endpoints."""

import re

from sqlalchemy.orm import Session

import core.contracts.gamespy.arcade_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.patch_tracking import file_download
from core.contracts.gamespy.arcade_results import ArcadeResult

from . import arena, catalog, chatclub, documents, media
from . import data as storage
from .common import Params, authenticated, content, number, plain, redirect
from .requests import ArcadeRequest
from .responses import ArcadeResponse


def _features(db: Session, p: Params) -> ArcadeResult:
    user = number(p["userid"])
    game_servers = number(p.get("gameservers", "0"), bits=8) == 1
    features = (
        storage.select_pt_subscriptions(db, {"uid": user, "servers": game_servers})
        or []
    )
    xml = '<?xml version="1.0" encoding="utf-8"?>\r\n<ArrayOfUserSubscriptionFeature xmlns="http://gamespy.net/">'
    xml += "".join(
        f"<UserSubscriptionFeature><FeatureID>{v}</FeatureID></UserSubscriptionFeature>"
        for v in features
    )
    return content(
        (xml + "</ArrayOfUserSubscriptionFeature>").encode(), "text/xml; charset=utf-8"
    )


def _dispatch(db: Session, request: fnt.ArcadeRequest) -> ArcadeResult:
    path = request.path
    headers = {k.lower(): v for k, v in request.headers.items()}
    host = re.sub(r":\d+$", "", headers.get("host", "").strip().lower()).rstrip(".")
    mime = headers.get("content-type", "")
    params = request.command.params
    if path == "/GetPlayerLadderRatings.aspx":
        return arena.ratings(db, request, host, params.get("gp", ""))
    if path.startswith("/software/imglib/"):
        return media.serve(db, request, params, mime)
    if path == "/crashupload.aspx":
        if request.method != "POST":
            return ArcadeResult(status=405, headers={"allow": "POST"})
        return media.crash(db, request, params, mime)
    if request.method == "POST" and path in {"/search/", "/search/search_result.aspx"}:
        return arena.search_form(request, host)
    if request.method not in {"GET", "HEAD"}:
        return ArcadeResult(status=405, headers={"allow": "GET, HEAD"})
    if path.startswith("/software/services/"):
        return catalog.serve(db, path, params)
    if path == "/software/downtime.txt":
        return plain("_")
    if path == "/users/features.asmx/GetFeatures":
        return _features(db, params)
    if path == "/software/chatclubs/club.aspx":
        return plain(chatclub.command(db, params))
    if path == "/ws/search":
        if host != "gws.ign.com":
            return ArcadeResult(status=404 if host else 400)
        return catalog.search(db, params)
    if path == "/dlfileraw.asp":
        return ArcadeResult.model_validate(
            file_download(db, params, arcade=True), from_attributes=True
        )
    if path == "/download.aspx":
        return documents.download(db, params)
    if path in {"/demospy/rpatch.asp", "/demospy/upatch.asp"}:
        if not authenticated(db, params):
            return ArcadeResult(status=403)
        file_id = number(params["file"], signed=True)
        return redirect(f"http://www.fileplanet.com/download.aspx?f={file_id}")
    if path == "/launchgame.aspx":
        number(params["f"], signed=True)
        return ArcadeResult(status=404)
    if re.fullmatch(r"[a-z0-9-]+\.arenasdk\.gamespy\.com", host):
        return arena.sdk(db, request, host)
    return documents.serve(db, request, host, params)


class ArcadeHandler(HandlerBase[ArcadeRequest]):
    _request: ArcadeRequest
    _result: ArcadeResult
    response: ArcadeResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.ArcadeRequest) -> ArcadeResult:
        try:
            with db.begin_nested():
                result = _dispatch(db, request)
        except (KeyError, ValueError):
            result = ArcadeResult(status=400)
        except catalog.CatalogError:
            result = ArcadeResult(status=503)
        if request.path in {
            "/GetPlayerLadderRatings.aspx",
            "/software/chatclubs/club.aspx",
            "/demospy/rpatch.asp",
            "/demospy/upatch.asp",
        }:
            result.headers["cache-control"] = "no-store"
        return result
