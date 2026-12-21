"""Wii application assets, including EULA pages, address lists and announcements."""

from datetime import UTC, datetime

from pydantic import BaseModel
from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.wapp_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.nintendo_wifi_connection.admin import authorized
from core.contracts.nintendo_wifi_connection.wapp_results import WAPPResult
from core.settings import runtime_options

from . import data as storage
from .requests import WAPPRequest
from .responses import WAPPResponse

_TOKEN = "UNISPY_WAPP_INTERNAL_TOKEN"
_MAX_BYTES = 16 * 1024**2


class _Publication(BaseModel):
    path: str
    content_type: str | None = None
    last_modified: int | None = None


def _publish(db: Session, request: fnt.WAPPRequest) -> WAPPResult:
    if not runtime_options.get(_TOKEN, "").strip():
        return WAPPResult(status=404)
    if not authorized(request, _TOKEN):
        return WAPPResult(status=401)
    if request.method != "POST":
        return WAPPResult(status=405)
    if request.invalid_publication:
        return WAPPResult(status=400)
    if len(request.body) > _MAX_BYTES:
        return WAPPResult(status=413)
    if (
        request.headers.get("content-type", "").partition(";")[0].strip().lower()
        != "application/json"
    ):
        return WAPPResult(status=415)
    try:
        data = _Publication.model_validate_json(request.body, strict=True)
        body = request.asset
        if body is None:
            raise ValueError
    except ValueError:
        return WAPPResult(status=400)
    path = data.path
    if not path or not 1 <= len(body) <= _MAX_BYTES:
        return WAPPResult(status=400)
    mime = (data.content_type or "").strip()
    if not 1 <= len(mime) <= 128 or not mime.isascii() or not mime.isprintable():
        mime = "application/octet-stream"
    try:
        modified = (
            datetime.now(UTC).replace(microsecond=0)
            if data.last_modified is None
            else datetime.fromtimestamp(data.last_modified, UTC)
        )
    except (ValueError, OverflowError, OSError):
        return WAPPResult(status=400)
    if (
        not request.asset_etag
        or len(request.asset_etag) > 128
        or not request.asset_etag.isprintable()
    ):
        return WAPPResult(status=400)
    storage.insert_wapp_assets(
        db,
        {
            "path": path,
            "mime": mime,
            "etag": request.asset_etag,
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
        path = request.asset_key
        if not path:
            return WAPPResult(status=404)
        # Keep the validator and content from the same revision without loading
        # a potentially multi-megabyte bytea for HEAD.
        asset = storage.select_wapp_assets_handle(db, {"path": path}).one_or_none()
        if not asset:
            return WAPPResult(status=404)
        metadata = dict(
            asset_modified=asset.last_modified.timestamp(),
            asset_size=asset.size,
            asset_type=asset.content_type,
            asset_tag=asset.etag,
        )
        if request.metadata_only:
            return WAPPResult(**metadata)
        body = storage.select_wapp_assets(db, {"path": path})
        if body is None:
            return WAPPResult(status=404)
        return WAPPResult(body=bytes(body), **metadata)
