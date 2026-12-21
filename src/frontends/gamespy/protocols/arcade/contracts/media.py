import io
import re

from PIL import Image

from .pages import ArcadeResult, Lookup, Page, Params, content, number, plain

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
    fetch: Lookup, route: str, request: Page, p: Params, mime: str
) -> ArcadeResult:
    if request.size > _IMAGE_LIMIT + 65536:
        return ArcadeResult(status=413)
    pid = number(p["pid"])
    if pid is None:
        return plain(_INVALID)
    folder = f"{pid // 1000000}/{pid // 1000 % 1000}/{pid % 1000}"
    if route == "userfilepost.asp":
        filename = p["fname"]
        if filename in {".", ".."} or not re.fullmatch(
            r"[a-zA-Z0-9_.-]{1,128}", filename
        ):
            return plain(_INVALID)
        data = request.upload
        if data is None:
            return plain("GSIERR: missing data")
        if len(data) > 65536:
            return plain(_INVALID)
        result = fetch("store_file", asset_path=f"{folder}/{filename}", body=data)
    else:
        picnum = number(p["picnum"])
        if picnum > 99999:
            return plain(_INVALID)
        kind, dimensions = (
            ("portraits", (96, 96)) if route == "ppost.asp" else ("icons", (20, 16))
        )
        try:
            if data_error := request.error:
                raise ValueError(data_error)
            image = _jpeg(request.upload or b"", dimensions)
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
        result = fetch(
            "store_image", asset_path=f"{kind}/user/{folder}/{picnum:05}", body=image
        )
    if result.status != 200:
        return plain(_INVALID)
    return plain("GSIOK")


def _owner(path: str) -> int | None:
    match = re.fullmatch(
        r"(?:[a-z]+/user/)?(0|[1-9][0-9]{0,3})/(0|[1-9][0-9]{0,2})/(0|[1-9][0-9]{0,2})/[^/]+",
        path,
    )
    if not match:
        return None
    high, middle, low = map(int, match.groups())
    pid = high * 1000000 + middle * 1000 + low
    return pid if 0 < pid <= 2147483647 else None


def serve(fetch: Lookup, request: Page, p: Params, mime: str) -> ArcadeResult:
    route = request.path.removeprefix("/software/imglib/")
    if route in {"userfilepost.asp", "ppost.asp", "ippost.asp"}:
        if request.method != "POST":
            return ArcadeResult(status=405, headers={"allow": "POST"})
        return _upload(fetch, route, request, p, mime)
    if request.method not in {"GET", "HEAD"} or len(route) > 256:
        return ArcadeResult(status=404)
    if route.startswith("userfiles/"):
        path = route.removeprefix("userfiles/").strip("/")
        pid = _owner(path)
        if pid is None:
            return ArcadeResult(status=404)
        row = fetch("file", profile=pid, asset_path=path)
        body = row.body if row.status == 200 else None
        if body is None:
            return ArcadeResult(status=404)
        response = content(bytes(body), "application/octet-stream")
        response.headers["x-content-type-options"] = "nosniff"
        return response
    if route.startswith(("portraits/user/", "icons/user/")):
        path = route.rstrip("/").removesuffix(".jpg").removesuffix(".jpeg")
        pid = _owner(path)
        if pid is None:
            return ArcadeResult(status=404)
        row = fetch("image", profile=pid, asset_path=path)
        body = row.body if row.status == 200 else None
        if body is not None:
            return content(bytes(body), "image/jpeg")
    return ArcadeResult(status=404)
