"""GameSpy patch lookup, usage accounting, subscription checks and FilePlanet."""

import time

from sqlalchemy.orm import Session

import core.contracts.gamespy.patch_tracking_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gamespy.patch_tracking_results import Download, PTResult

from . import data as storage
from .requests import PTRequest
from .responses import PTResponse


def file_download(db: Session, file_id: int, game: str) -> Download | None:
    rows = storage.with_pt_files(db, {"id": file_id, "limit": 4097, "game": game}).all()
    if not rows:
        return None
    return Download(
        description=rows[0].description,
        size=rows[0].size,
        mirrors=[(row.name, row.url) for row in rows if row.name is not None],
    )


def _observe(db: Session, p: dict[str, object]) -> None:
    storage.insert_pt_products(db, p)
    storage.insert_pt_distributions(db, p)
    storage.insert_pt_versions(db, p)


def _usage(db: Session, p: dict[str, object]) -> None:
    # _observe holds the product row lock to the end of this transaction.
    kind = "use"
    if p["unique"] or p["uid"] is not None:
        identity = f"unique:{p['unique']}" if p["unique"] else f"gp:{p['uid']}"
        p = {**p, "identity": identity}
        previous = storage.select_pt_usage_state(db, p)
        if previous is None:
            kind = "install"
        elif previous != p["version"]:
            kind = "upgrade"
        storage.insert_pt_usage_state(db, p)
    storage.insert_pt_usage_events(db, {**p, "kind": kind})
    storage.insert_pt_usage_hourly(
        db,
        {**p, "installs": int(kind == "install"), "upgrades": int(kind == "upgrade")},
    )


class PTHandler(HandlerBase[PTRequest]):
    _request: PTRequest
    _result: PTResult
    response: PTResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.PTRequest) -> PTResult:

        if request.action == "download":
            return PTResult(
                action="download",
                download=file_download(db, request.file_id, request.game),
            )
        if request.action == "subscription":
            return PTResult(
                subscribed=bool(
                    request.uid is not None
                    and request.email
                    and storage.select_pt_subscriptions(
                        db, {"uid": request.uid, "email": request.email}
                    )
                )
            )
        now = int(time.time())
        p = request.model_dump(
            include={"uid", "unique", "product", "dist", "version", "game"}
        )
        p.update(ts=now, bucket=now - now % 3600, game=request.game or None)
        _observe(db, p)
        if request.track:
            _usage(db, p)
        if request.action == "version":
            route = storage.with_pt_current_versions(db, p).first()
            if route is not None:
                return PTResult(
                    title=route.title,
                    url=route.download_url or "",
                    mandatory=bool(route.mandatory),
                    file_id=route.file_id or 0,
                )
        return PTResult(action=request.action)
