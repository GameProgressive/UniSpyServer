"""Authenticated binary uploads and limited crash storage."""

import io
import json
import re

from PIL import Image
from sqlalchemy.orm import Session

import core.contracts.gamespy.arcade_requests as fnt
from core.contracts.gamespy.arcade_results import ArcadeResult

from . import data as storage
from .common import Params, authenticated, content, number, plain

_IMAGE_LIMIT = 2 * 1024 * 1024
_INVALID = "GSIERR: invalid request"


def _jpeg(data: bytes, expected: tuple[int, int]) -> bytes:
    output = io.BytesIO()
    try:
        with Image.open(
            io.BytesIO(data), formats=["JPEG", "PNG", "GIF", "BMP", "PSD"]
        ) as image:
            if image.size != expected:
                raise ValueError("incorrect image dimensions")
            image.convert("RGB").save(output, format="JPEG", quality=90)
    except (
        OSError,
        Image.DecompressionBombError,
        SyntaxError,
        IndexError,
        OverflowError,
    ) as exc:
        raise ValueError("unrecognized image") from exc
    return output.getvalue()


def _upload(
    db: Session, route: str, request: fnt.ArcadeRequest, p: Params, mime: str
) -> ArcadeResult:
    if request.command.size > _IMAGE_LIMIT + 65536:
        return ArcadeResult(status=413)
    pid = authenticated(db, p)
    if pid is None:
        return plain(_INVALID)
    folder = f"{pid // 1000000}/{pid // 1000 % 1000}/{pid % 1000}"
    if route == "userfilepost.asp":
        filename = p["fname"]
        if filename in {".", ".."} or not re.fullmatch(
            r"[a-zA-Z0-9_.-]{1,128}", filename
        ):
            return plain(_INVALID)
        data = request.command.upload
        if data is None:
            return plain("GSIERR: missing data")
        if len(data) > 65536:
            return plain(_INVALID)
        storage.insert_arcade_user_files(
            db, {"pid": pid, "path": f"{folder}/{filename}", "data": data}
        )
    else:
        picnum = number(p["picnum"])
        if picnum > 99999:
            return plain(_INVALID)
        kind, dimensions = (
            ("portraits", (96, 96)) if route == "ppost.asp" else ("icons", (20, 16))
        )
        try:
            if data_error := request.command.error:
                raise ValueError(data_error)
            image = _jpeg(request.command.upload or b"", dimensions)
        except ValueError as exc:
            message = str(exc)
            if message not in {
                "incorrect image dimensions",
                "multiple images",
                "invalid image size",
                "missing image",
                "unrecognized image",
            }:
                message = "invalid upload"
            return plain("GSIERR: " + message)
        storage.insert_arcade_profile_images(
            db, {"pid": pid, "path": f"{kind}/user/{folder}/{picnum:05}", "data": image}
        )
    return plain("GSIOK")


def serve(
    db: Session, request: fnt.ArcadeRequest, p: Params, mime: str
) -> ArcadeResult:
    route = request.path.removeprefix("/software/imglib/")
    if route in {"userfilepost.asp", "ppost.asp", "ippost.asp"}:
        if request.method != "POST":
            return ArcadeResult(status=405, headers={"allow": "POST"})
        return _upload(db, route, request, p, mime)
    if request.method not in {"GET", "HEAD"} or len(route) > 256:
        return ArcadeResult(status=404)
    if route.startswith("userfiles/"):
        path = route.removeprefix("userfiles/").strip("/")
        body = storage.select_arcade_user_files(db, {"path": path})
        if body is None:
            return ArcadeResult(status=404)
        response = content(bytes(body), "application/octet-stream")
        response.headers["x-content-type-options"] = "nosniff"
        return response
    if route.startswith(("portraits/user/", "icons/user/")):
        path = route.rstrip("/").removesuffix(".jpg").removesuffix(".jpeg")
        body = storage.select_arcade_profile_images(db, {"path": path})
        if body is not None:
            return content(bytes(body), "image/jpeg")
    return ArcadeResult(status=404)


def crash(
    db: Session, request: fnt.ArcadeRequest, p: Params, mime: str
) -> ArcadeResult:
    if len(request.body) > 8 * 1024 * 1024:
        return ArcadeResult(status=413)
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
    return content(b"<Close />", "text/xml; charset=Windows-1252")
