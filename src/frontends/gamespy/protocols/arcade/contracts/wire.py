import hashlib
import re
from email.message import Message
from email.parser import BytesHeaderParser
from urllib.parse import parse_qsl, unquote_to_bytes

from cryptography.fernet import Fernet, InvalidToken

from core.contracts.arcade import ArcadeFields
from core.contracts.gateway import Request, Response
from core.settings import runtime_options

from .catalog import encode
from .pages import Page, number
from .routing import dispatch
from .services import CatalogError

_IMAGE_LIMIT = 2 * 1024 * 1024
Params = dict[str, str]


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


def _user_data(body: bytes) -> bytes | None:
    # Preserve non-UTF8 bytes supplied as percent-encoded form data.
    for item in body.split(b"&", 64):
        name, _, data = item.partition(b"=")
        if unquote_to_bytes(name).lower() == b"data":
            return unquote_to_bytes(data.replace(b"+", b" "))
    return None


def query(raw: str):
    pairs = parse_qsl(raw, keep_blank_values=True, max_num_fields=128, errors="strict")
    values: Params = {}
    for key, value in pairs:
        if "\0" in key or "\0" in value:
            raise ValueError("Invalid query")
        values.setdefault(key.lower(), value)
    return pairs, values


def exchange(name, request: Request, call) -> Response:
    try:
        pairs, params = query(request.query)
        if request.path == "/dlfileraw.asp" and request.method in {"GET", "HEAD"}:
            from ...patch_tracking.contracts.wire import _number

            try:
                download_id = _number(params["file"])
            except KeyError:
                return Response(status=400)
        club = request.path == "/software/chatclubs/club.aspx"
        private = ""
        if club:
            if not _valid(params.get("title", "").strip()):
                params["title"] = ""
            private = params.pop("privpw", "").strip()
            params.pop("room_error", None)
            params.pop("room_token", None)
            if private:
                if len(private) > 32 or any(
                    c in private for c in ("\r", "\n", chr(92))
                ):
                    params["room_error"] = "invalid"
                else:
                    try:
                        params["room_token"] = (
                            _cipher().encrypt(private.encode()).decode()
                        )
                    except ValueError:
                        params["room_error"] = "unavailable"
        sensitive = club or "ppass" in params or "passmd5" in params
        if password := params.get("ppass"):
            params["ppass"] = hashlib.md5(
                password.encode(), usedforsecurity=False
            ).hexdigest()
        if sensitive:
            pairs = [
                (k, v)
                for k, v in pairs
                if k.lower() not in ("ppass", "privpw", "passmd5")
            ]
        data = Page(
            pairs=pairs,
            params=params,
            size=len(request.body),
            method=request.method,
            path=request.path,
            query="" if sensitive else request.query,
            headers=request.headers,
            body=request.body,
        )
        if request.path.startswith("/software/services/"):
            from urllib.parse import unquote

            data.service_path = unquote(
                request.path.removeprefix("/software/services/"), errors="strict"
            )
            data.services = list(
                dict.fromkeys(
                    k.strip().lower() for k in params.get("services", "").split("\\")
                )
            )
            data.features = [
                v.strip().lower()
                for v in re.split(r"[\\,;]", params.get("featureids", ""))
                if v.strip()
            ]
        if request.method == "POST" and request.path in (
            "/search/",
            "/search/search_result.aspx",
        ):
            if data.size <= 65536:
                data.search = query(request.body.decode())[1]
        elif (
            request.path.startswith("/software/imglib/")
            and request.method == "POST"
            and data.size <= _IMAGE_LIMIT + 65536
        ):
            if request.path.endswith("/userfilepost.asp"):
                data.upload = _user_data(request.body)
            else:
                mime = next(
                    (
                        v
                        for k, v in request.headers.items()
                        if k.lower() == "content-type"
                    ),
                    "",
                )
                try:
                    data.upload = _image_part(mime, request.body)
                except ValueError as exc:
                    data.error = str(exc)
    except ValueError:
        return Response(status=400)
    if request.path == "/dlfileraw.asp" and request.method in {"GET", "HEAD"}:
        data.download_id = download_id

    def fetch(action, *, body=b"", **values):
        if action in ("club", "authorize", "store_file", "store_image"):
            values["profile"] = number(params["pid"])
            if action == "club":
                values["grant"] = params["passmd5"]
                values["room_token"] = (
                    params.get("room_token", "").encode("ascii") or None
                )
                values["params"] = {
                    key: params[key]
                    for key in ("cmd", "chan", "title", "room_error")
                    if key in params
                }
            else:
                values["owner"] = number(params["uid"])
                values["grant"] = params["ppass"]
        clean = request.model_copy(update={"query": "", "body": body})
        return call(clean, ArcadeFields(action=action, **values))

    try:
        page = dispatch(fetch, data)
        page.body = encode(page)
        if len(page.body) > 16 * 1024**2:
            return Response(status=503)
        if club or request.path in {
            "/GetPlayerLadderRatings.aspx",
            "/demospy/rpatch.asp",
            "/demospy/upatch.asp",
        }:
            page.headers["cache-control"] = "no-store"
        result = Response.model_validate(page, from_attributes=True)
    except (KeyError, ValueError):
        return Response(status=400)
    except CatalogError:
        return Response(status=503)
    if club and result.body.startswith(b"OK_GETPW" + bytes([92])) and result.body[9:]:
        try:
            password = _cipher().decrypt(result.body[9:]).decode()
            result.body = result.body[:9] + password.encode("cp1252", "replace")
        except (ValueError, InvalidToken):
            result.body = b"ERR_FAILURE" + bytes([92]) + b"Internal error"
    elif club and private and result.body.startswith(b"OK_MODIFY" + bytes([92])):
        result.body += bytes([92]) + private.encode("cp1252", "replace")
    return result


def _cipher() -> Fernet:
    return Fernet(runtime_options.get("UNISPY_ARCADE_ROOM_KEY", "").encode())


def _valid(title: str) -> bool:
    parts = title.split("|")
    if (
        re.search(r"[\\\r\n]", title)
        or len(title) > 512
        or not parts[0].strip()
        or len(parts[0]) > 64
    ):
        return False
    return len(parts) == 1 or (
        len(parts) == 4
        and len(parts[1]) <= 255
        and re.fullmatch("[a-zA-Z0-9_]{0,16}", parts[2]) is not None
        and re.fullmatch("[a-fA-F0-9]{1,8}", parts[3]) is not None
    )
