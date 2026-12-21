import re
from urllib.parse import parse_qsl

from core.contracts.gamespy.patch_tracking_requests import PatchCommand
from core.contracts.gamespy.patch_tracking_results import Download, PTResult
from core.contracts.gateway import Response

_TEXT = {"content-type": "text/plain; charset=utf-8"}
_VERSION = "/motd/vercheck.asp"
_BEACON = "/motd/motd.asp"


def _number(raw: str, bits: int = 32, signed: bool = True) -> int:
    if not re.fullmatch(r"[+-]?[0-9]+", raw):
        raise ValueError("Invalid number")
    value = int(raw)
    limit = 2 ** (bits - 1 if signed else bits)
    if not (-limit if signed else 0) <= value < limit:
        raise ValueError("Out of range")
    return value


def _cookie(value: int) -> int | None:
    """Integer arithmetic used by the original subscription client."""
    if not 0 <= value <= (2**63 - 1) // 10:
        return None
    result = value * 10 - 239 - (value // 4) * 16
    for x in range(value // 43 - 1, value // 43 + 999):
        delta = value - (x * 128 + 183) // 3
        if delta < 0:
            break
        if delta <= 21:
            result += 256
            break
    return result


def download_response(download: Download | None, arcade=False):
    headers = (
        {
            "content-type": "text/plain; charset=Windows-1252",
            "cache-control": "no-cache",
        }
        if arcade
        else _TEXT
    )
    invalid = Response(status=503 if arcade else 500, headers=headers)
    if download is None:
        return Response(status=404, headers=headers)
    rows = download.mirrors
    lines = [download.description, download.size]
    if (
        not arcade
        and (
            any(not v.strip() for v in lines)
            or len(lines[1].encode()) > 63
            or len(rows) > 32
        )
        or len(rows) > 4096
    ):
        return invalid
    for name, url in rows:
        if any((not arcade and not v.strip()) or "\t" in v for v in (name, url)):
            return invalid
        lines.append(f"{name}\t{url}")
    if any(
        (not arcade and len(line.encode()) > 253) or "\r" in line or "\n" in line
        for line in lines
    ):
        return invalid
    return Response(body=("\r\n".join(lines) + "\r\n").encode(), headers=headers)


def render(route: PTResult):
    if route.subscribed is not None:
        return Response(
            body=b"\\isreg\\1" if route.subscribed else b"\\isreg\\0", headers=_TEXT
        )
    if route.title is None:
        return Response(body=b"\\newver\\0\\final\\", headers=_TEXT)
    url = route.url or ""
    if (
        len(route.title.encode()) > 254
        or len(url.encode()) > 100
        or re.search(r"[\\\r\n]", route.title + url)
    ):
        return Response(status=500, headers=_TEXT)
    body = (
        f"\\newver\\1\\lockout\\{int(route.mandatory)}\\fpfileid\\{route.file_id or 0}"
        f"\\newvername\\{route.title}\\dlurl\\{url}\\final\\"
    )
    return Response(body=body.encode(), headers=_TEXT)


def exchange(name, request, call):
    path = request.path
    if path not in {_VERSION, _BEACON, "/dlfileraw.asp", "/motd/validate.asp"}:
        return Response(status=404)
    if request.method not in {"GET", "HEAD"}:
        return Response(status=405, headers={"allow": "GET, HEAD"})
    if request.method == "HEAD" and path in {_VERSION, _BEACON}:
        return Response(headers=_TEXT)
    try:
        params: dict[str, str] = {}
        for name, value in parse_qsl(
            request.query, keep_blank_values=True, errors="strict", max_num_fields=64
        ):
            if name in params or "\0" in value or len(value.encode()) > 1024:
                raise ValueError("Invalid PT query")
            params[name] = value
        game = params.get("gamename", "").strip().lower()
        cookie = None
        if path == "/dlfileraw.asp":
            data = PatchCommand(
                action="download", file_id=_number(params["file"]), game=game
            )
        elif path == "/motd/validate.asp":
            uid = (
                _number(params["userid"], signed=False) if "userid" in params else None
            )
            cookie = (
                _cookie(_number(params["cookie"], 64)) if "cookie" in params else None
            )

            data = PatchCommand(
                action="subscription", uid=uid, email=params.get("email", "")
            )
        else:
            data = PatchCommand(
                action="usage" if path == _BEACON else "version",
                product=_number(params["productid"]),
                version=params["versionuniqueid"],
                dist=_number(params.get("distid", "0")),
                uid=_number(params["userid"]) if "userid" in params else None,
                unique=params.get("uniqueid", "").strip() or None,
                game=game,
                track=path == _BEACON
                or "userid" in params
                or bool(params.get("uniqueid")),
            )
    except (ValueError, KeyError):
        return Response(status=400, headers=_TEXT)
    response = call(request.model_copy(update={"query": "", "body": b""}), data)
    if (
        data.action == "subscription"
        and cookie is not None
        and response.body == b"\\isreg\\1"
    ):
        response.body += f"\\cookie\\{cookie}\\".encode()
    return response
