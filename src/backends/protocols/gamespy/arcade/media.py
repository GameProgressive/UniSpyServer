import json
import re

from sqlalchemy.orm import Session

from core.contracts.gamespy.arcade_requests import ArcadeRequest
from core.contracts.gamespy.arcade_results import ArcadeResult

from . import data as storage
from .common import authenticated


def store(db: Session, request: ArcadeRequest) -> ArcadeResult:
    pid = authenticated(db, request)
    if pid is None:
        return ArcadeResult(status=403)
    folder = f"{pid // 1000000}/{pid // 1000 % 1000}/{pid % 1000}"
    path = request.asset_path
    if request.action == "store_file":
        if not path.startswith(folder + "/") or len(request.body) > 65536:
            return ArcadeResult(status=400)
        insert = storage.insert_arcade_user_files
    else:
        if (
            not path.startswith(
                ("portraits/user/" + folder + "/", "icons/user/" + folder + "/")
            )
            or len(request.body) > 2 * 1024**2
        ):
            return ArcadeResult(status=400)
        insert = storage.insert_arcade_profile_images
    if ".." in path.split("/") or len(path) > 256:
        return ArcadeResult(status=400)
    insert(db, {"pid": pid, "path": path, "data": request.body})
    return ArcadeResult()


def crash(db: Session, request: ArcadeRequest) -> ArcadeResult:
    if len(request.body) > 8 * 1024 * 1024:
        return ArcadeResult(status=413)
    p, mime = request.params, request.media_type
    limits = {
        "productid": 64,
        "versionid": 64,
        "profileid": 64,
        "distid": 64,
        "code": 64,
        "address": 64,
        "module": 512,
        "extra": 2048,
    }
    meta = {k: p[k] for k in limits if k in p}
    for key, value in meta.items():
        if len(value.encode()) > limits[key] or (
            key != "extra" and re.search(r"[\r\n]", value)
        ):
            return ArcadeResult(status=400)
    storage.select_crash(db)
    count, total = storage.select_arcade_crash_reports(db).one()
    if count >= 1024 or total + len(request.body) > 256 * 1024 * 1024:
        return ArcadeResult(status=503)
    storage.insert_arcade_crash_reports(
        db, {"meta": json.dumps(meta), "mime": mime, "body": request.body}
    )
    return ArcadeResult()
