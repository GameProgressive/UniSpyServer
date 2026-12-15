"""Authenticated binary uploads and limited crash storage."""

import io
import json
import re
from email.message import Message
from email.parser import BytesHeaderParser
from urllib.parse import unquote_to_bytes

from PIL import Image
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Request, Response

from .common import Params, authenticated, content, number, plain

_IMAGE_LIMIT = 2 * 1024 * 1024
_INVALID = "GSIERR: invalid request"


def _image_part(mime: str, body: bytes) -> bytes:
    msg = Message()
    msg["Content-Type"] = mime
    boundary = msg.get_boundary()
    if (
        msg.get_content_type() != "multipart/form-data"
        or not boundary
        or len(boundary) > 70
    ):
        raise ValueError("invalid upload")
    delimiter = b"\r\n--" + boundary.encode("ascii")
    parts = (b"\r\n" + body).split(delimiter, 34)
    if len(parts) > 34 or not parts[-1].startswith(b"--"):
        raise ValueError("invalid upload")
    found = None
    for part in parts[1:-1]:
        headers, separator, data = part.removeprefix(b"\r\n").partition(b"\r\n\r\n")
        if not separator or len(headers) > 8192:
            raise ValueError("invalid upload")
        info = BytesHeaderParser().parsebytes(headers)
        name = info.get_param("name", header="content-disposition")
        if not isinstance(name, str) or name.lower() not in {"file1", "image"}:
            continue
        if found is not None:
            raise ValueError("multiple images")
        found = data
    if found is None:
        raise ValueError("missing image")
    if not 0 < len(found) <= _IMAGE_LIMIT:
        raise ValueError("invalid image size")
    return found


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


def _user_data(body: bytes) -> bytes | None:
    # Preserve non-UTF8 bytes supplied as percent-encoded form data.
    for item in body.split(b"&", 64):
        name, _, data = item.partition(b"=")
        if unquote_to_bytes(name).lower() == b"data":
            return unquote_to_bytes(data.replace(b"+", b" "))
    return None


def _upload(
    db: Session, route: str, request: Request, p: Params, mime: str
) -> Response:
    if len(request.body) > _IMAGE_LIMIT + 65536:
        return Response(status=413)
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
        data = _user_data(request.body)
        if data is None:
            return plain("GSIERR: missing data")
        if len(data) > 65536:
            return plain(_INVALID)
        db.execute(
            text("""
            INSERT INTO gamespy.arcade_user_files (profile_id,public_path,body)
            VALUES (:pid,:path,:data) ON CONFLICT(public_path)
            DO UPDATE SET body=excluded.body,updated_at=now()
        """),
            {"pid": pid, "path": f"{folder}/{filename}", "data": data},
        )
    else:
        picnum = number(p["picnum"])
        if picnum > 99999:
            return plain(_INVALID)
        kind, dimensions = (
            ("portraits", (96, 96)) if route == "ppost.asp" else ("icons", (20, 16))
        )
        try:
            image = _jpeg(_image_part(mime, request.body), dimensions)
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
        db.execute(
            text("""
            INSERT INTO gamespy.arcade_profile_images (profile_id,public_path,body)
            VALUES (:pid,:path,:data) ON CONFLICT(public_path)
            DO UPDATE SET body=excluded.body,updated_at=now()
        """),
            {"pid": pid, "path": f"{kind}/user/{folder}/{picnum:05}", "data": image},
        )
    return plain("GSIOK")


def serve(db: Session, request: Request, p: Params, mime: str) -> Response:
    route = request.path.removeprefix("/software/imglib/")
    if route in {"userfilepost.asp", "ppost.asp", "ippost.asp"}:
        if request.method != "POST":
            return Response(status=405, headers={"allow": "POST"})
        return _upload(db, route, request, p, mime)
    if request.method not in {"GET", "HEAD"} or len(route) > 256:
        return Response(status=404)
    if route.startswith("userfiles/"):
        path = route.removeprefix("userfiles/").strip("/")
        body = db.scalar(
            text("SELECT body FROM gamespy.arcade_user_files WHERE public_path=:path"),
            {"path": path},
        )
        if body is None:
            return Response(status=404)
        response = content(bytes(body), "application/octet-stream")
        response.headers["x-content-type-options"] = "nosniff"
        return response
    if route.startswith(("portraits/user/", "icons/user/")):
        path = route.rstrip("/").removesuffix(".jpg").removesuffix(".jpeg")
        body = db.scalar(
            text(
                "SELECT body FROM gamespy.arcade_profile_images WHERE public_path=:path"
            ),
            {"path": path},
        )
        if body is not None:
            return content(bytes(body), "image/jpeg")
    return Response(status=404)


def crash(db: Session, request: Request, p: Params, mime: str) -> Response:
    if len(request.body) > 8 * 1024 * 1024:
        return Response(status=413)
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
            return Response(status=400)
    db.execute(text("SELECT pg_advisory_xact_lock(646513982106)"))
    count, total = db.execute(
        text("""
        SELECT count(*),coalesce(sum(octet_length(body)),0) FROM gamespy.arcade_crash_reports
    """)
    ).one()
    if count >= 1024 or total + len(request.body) > 256 * 1024 * 1024:
        return Response(status=503)
    db.execute(
        text("""
        INSERT INTO gamespy.arcade_crash_reports(metadata,content_type,body)
        VALUES (CAST(:meta AS jsonb),:mime,:body)
    """),
        {"meta": json.dumps(meta), "mime": mime, "body": request.body},
    )
    return content(b"<Close />", "text/xml; charset=Windows-1252")
