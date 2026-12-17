"""Wii application assets, including EULA pages, address lists and announcements."""

import base64
import hashlib
import re
from datetime import UTC, datetime
from email.utils import format_datetime
from urllib.parse import unquote

from pydantic import BaseModel
from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.wapp_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.nintendo_wifi_connection.admin import authorized
from core.contracts.nintendo_wifi_connection.http import Request
from core.contracts.nintendo_wifi_connection.wapp_results import WAPPResult
from core.settings import runtime_options

from . import data as storage
from .requests import WAPPRequest
from .responses import WAPPResponse

_TOKEN = "UNISPY_WAPP_INTERNAL_TOKEN"
_MAX_BYTES = 16 * 1024**2
_TAG = re.compile(r'(?:W/)?("[!\x23-\x7e\x80-\xff]*")')
_DATE_FORMATS = (
    "%a, %d %b %Y %H:%M:%S GMT",
    "%A, %d-%b-%y %H:%M:%S GMT",
    "%a %b %d %H:%M:%S %Y",
)


class _Publication(BaseModel):
    path: str
    content_type: str | None = None
    last_modified: str | None = None
    body_base64: str


def _asset_path(value: str) -> str | None:
    path = value.strip().lstrip("/")
    if (
        not 1 <= len(path) <= 240
        or not path.isascii()
        or not path.isprintable()
        or "\\" in path
        or any(part in ("", ".", "..") for part in path.split("/"))
        or path.startswith("internal/")
    ):
        return None
    return path


def _http_date(raw: str) -> datetime | None:
    # Accept the two obsolete HTTP-date formats as well as IMF-fixdate. Do
    # not let a permissive mail-date parser ignore an extra, combined header.
    if not raw or len(raw) > 64 or not raw.isascii():
        return None
    for fmt in _DATE_FORMATS:
        try:
            date = datetime.strptime(raw.strip(), fmt).replace(tzinfo=UTC)
        except ValueError:
            continue
        # strptime otherwise accepts an incorrect weekday and ignores it.
        expected = format_datetime(date, usegmt=True)[:3]
        if date.year >= 1970 and raw.strip()[:3] == expected:
            return date
    return None


def _matches(tags: str, etag: str) -> bool:
    """Weak comparison with a complete, valid list. Opaque tags may contain commas."""
    if tags.strip() == "*":
        return True
    pos = 0
    matched = False
    while pos < len(tags):
        if tags[pos] in " \t,":
            pos += 1
            continue
        tag = _TAG.match(tags, pos)
        if not tag:
            return False
        matched |= tag[1] == etag
        pos = tag.end()
        while pos < len(tags) and tags[pos] in " \t":
            pos += 1
        if pos < len(tags) and tags[pos] != ",":
            return False
    return matched


def _publish(db: Session, request: Request) -> WAPPResult:
    if not runtime_options.get(_TOKEN, "").strip():
        return WAPPResult(status=404)
    if not authorized(request, _TOKEN):
        return WAPPResult(status=401)
    if request.method != "POST":
        return WAPPResult(status=405)
    if len(request.body) > _MAX_BYTES:
        return WAPPResult(status=413)
    if (
        request.headers.get("content-type", "").partition(";")[0].strip().lower()
        != "application/json"
    ):
        return WAPPResult(status=415)
    try:
        data = _Publication.model_validate_json(request.body, strict=True)
        body = base64.b64decode(data.body_base64.strip(), validate=True)
    except ValueError:
        return WAPPResult(status=400)
    path = _asset_path(data.path)
    if not path or not 1 <= len(body) <= _MAX_BYTES:
        return WAPPResult(status=400)
    mime = (data.content_type or "").strip()
    if not 1 <= len(mime) <= 128 or not mime.isascii() or not mime.isprintable():
        mime = "application/octet-stream"
    date = (data.last_modified or "").strip()
    modified = _http_date(date) if date else datetime.now(UTC).replace(microsecond=0)
    if modified is None:
        return WAPPResult(status=400)
    storage.insert_wapp_assets(
        db,
        {
            "path": path,
            "mime": mime,
            "etag": '"' + hashlib.sha256(body).hexdigest() + '"',
            "modified": modified,
            "body": body,
        },
    )
    return WAPPResult(status=204)


class WAPPHandler(HandlerBase[WAPPRequest]):
    _request: WAPPRequest
    _result: WAPPResult
    response: WAPPResponse

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = WAPPResult(status=self._error)
            return
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.WAPPRequest) -> WAPPResult:
        if request.path == "/internal/wapp/assets":
            return _publish(db, request)
        if request.method not in ("GET", "HEAD"):
            return WAPPResult(status=405)
        if request.path == "/":
            return WAPPResult(
                body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
            )
        path = _asset_path(unquote(request.path))
        if not path:
            return WAPPResult(status=404)
        # Keep the validator and content from the same revision without loading
        # a potentially multi-megabyte bytea for HEAD or a cache hit.
        asset = storage.select_wapp_assets_handle(db, {"path": path}).one_or_none()
        if not asset:
            return WAPPResult(status=404)
        modified = asset.last_modified.astimezone(UTC)
        headers = {
            "ETag": asset.etag,
            "Last-Modified": format_datetime(modified, usegmt=True),
            "Server": "WiiApp",
        }
        if "if-none-match" in request.headers:
            unchanged = _matches(request.headers["if-none-match"], asset.etag)
        else:
            since = _http_date(request.headers.get("if-modified-since", ""))
            unchanged = since is not None and modified <= since
        if unchanged:
            return WAPPResult(status=304, headers=headers)
        headers["Content-Type"] = asset.content_type
        headers["Content-Length"] = str(asset.size)
        if request.method == "HEAD":
            return WAPPResult(headers=headers)
        body = storage.select_wapp_assets(db, {"path": path})
        if body is None:
            return WAPPResult(status=404)
        return WAPPResult(body=bytes(body), headers=headers)
