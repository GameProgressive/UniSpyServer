"""Legacy GameSpy Arcade HTTP endpoints."""

from sqlalchemy.orm import Session

import core.contracts.gamespy.arcade_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.patch_tracking import file_download
from core.contracts.gamespy.arcade_results import ArcadeResult

from . import arena, chatclub, media
from . import data as storage
from .common import authenticated
from .requests import ArcadeRequest
from .responses import ArcadeResponse


def _dispatch(db: Session, r: fnt.ArcadeRequest) -> ArcadeResult:
    match r.action:
        case "ratings":
            return arena.ratings(db, r, r.host, r.grant)
        case "standings":
            return arena.sdk(db, r, r.host)
        case "store_file" | "store_image":
            return media.store(db, r)
        case "file" | "image":
            read = (
                storage.select_arcade_user_files
                if r.action == "file"
                else storage.select_arcade_profile_images
            )
            blob = read(db, {"pid": r.profile, "path": r.asset_path})
            return (
                ArcadeResult(body=bytes(blob))
                if blob is not None
                else ArcadeResult(status=404)
            )
        case "crash":
            return media.crash(db, r)
        case "features":
            values = (
                storage.select_pt_subscriptions(
                    db, {"uid": r.owner, "servers": r.servers}
                )
                or []
            )
            return ArcadeResult(catalog=dict(features=list(values)))
        case "club":
            result = chatclub.command(db, r)
            return ArcadeResult(room_token=result.pop("secret", None), catalog=result)
        case "download":
            return ArcadeResult(download=file_download(db, r.file_id, r.game))
        case "authorize":
            return ArcadeResult(status=200 if authenticated(db, r) else 403)
        case "services":
            rows = storage.select_arcade_service_files(
                db, {"files": r.include_files, "key": r.service}
            )
            return ArcadeResult(services=[dict(row) for row in rows.mappings()])
        case "resource":
            row = storage.select_arcade_services(
                db, {"key": r.service, "name": r.asset_path, "version": r.version}
            ).first()
            return (
                ArcadeResult(body=bytes(row.body), media_type=row.content_type)
                if row
                else ArcadeResult(status=404)
            )
        case "publication":
            return ArcadeResult(
                location=storage.select_arcade_file_publications(
                    db, {"file": r.file_id}
                )
                or ""
            )
        case "counts":
            rows = storage.select_game_server_caches(db)
            return ArcadeResult(catalog={r.game: r.players for r in rows})
        case "document":
            row = storage.with_arcade_documents(
                db,
                {
                    "host": r.host,
                    "path": r.asset_path,
                    "query": r.asset_query,
                    "aliases": r.aliases,
                },
            ).first()
            return (
                ArcadeResult(
                    body=bytes(row.body),
                    media_type=row.content_type,
                    cache=row.cache_control,
                )
                if row
                else ArcadeResult(status=404)
            )
        case _:
            return ArcadeResult(status=404)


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
        return result
