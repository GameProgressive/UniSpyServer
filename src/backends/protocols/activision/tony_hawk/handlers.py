"""Tony Hawk Underground HTTP content, vault uploads and review."""

import json
from dataclasses import asdict

from sqlalchemy.orm import Session

import core.contracts.activision.tony_hawk_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts import tony_hawk as wire
from core.contracts.activision.tony_hawk_results import TonyHawkResult

from . import data as storage
from .requests import TonyHawkRequest
from .responses import TonyHawkResponse


def _upload(db: Session, request: fnt.TonyHawkRequest) -> TonyHawkResult:
    if len(request.body) > wire.MAX_REQUEST:
        return TonyHawkResult(status=413)
    # A row lock serializes quota checks across backend workers and against
    # publication replacement. Include unsuccessful uploads in the rate limit.
    limits = storage.select_th_publication_settings(db).one_or_none()
    if not limits:
        return TonyHawkResult(status=503)
    storage.delete_th_upload_rate(db)
    if not storage.insert_th_upload_rate(
        db, {"ip": request.client_ip, "limit": limits.uploads_per_minute}
    ):
        return TonyHawkResult(status=429)
    body = request.body
    item = request.upload
    if (
        item is None
        or not request.storage_name
        or not request.public_line
        or not request.review_line
    ):
        return TonyHawkResult(status=400)
    vaults = dict(storage.select_th_vaults(db).all())
    if not vaults:
        return TonyHawkResult(status=503)
    if item.filetype not in vaults:
        return TonyHawkResult(status=400)
    count, total = storage.select_th_uploads(db).one()
    if (
        count >= limits.upload_quota_files
        or total + len(body) > limits.upload_quota_bytes
    ):
        return TonyHawkResult(status=507)
    storage.insert_th_uploads(
        db,
        {
            "root": vaults[item.filetype],
            "name": request.storage_name,
            "metadata": json.dumps(
                asdict(item)
                | {
                    "public_line": request.public_line,
                    "review_line": request.review_line,
                }
            ),
            "body": body,
        },
    )
    return TonyHawkResult(uploaded=True)


def _listing(db: Session, root: str, filetype: str, published: bool) -> TonyHawkResult:
    rows = storage.select_th_uploads_listing(
        db, {"root": root, "type": filetype, "published": published}
    )
    lines = []
    for row in rows:
        line = row.upload.get("public_line" if published else "review_line")
        if not isinstance(line, str) or not line:
            return TonyHawkResult(status=503)
        lines.append(line)

    return TonyHawkResult(lines=lines)


def _vault(db: Session, request: fnt.TonyHawkRequest) -> TonyHawkResult:
    root = request.root
    info = storage.select_th_reviewers(
        db, {"root": root, "ip": request.client_ip}
    ).one_or_none()
    if not info:
        return TonyHawkResult(status=404)
    if request.vault == "public":
        return _listing(db, root, info.filetype, True)
    if request.vault == "pending":
        if not info.reviewer:
            return TonyHawkResult(status=404)
        return _listing(db, root, info.filetype, False)
    name = request.file_name
    if not name:
        return TonyHawkResult(status=404)
    body = storage.select_th_uploads_vault(
        db,
        {
            "root": root,
            "name": name,
            "type": info.filetype,
            "review": info.reviewer and request.review,
        },
    )
    return (
        TonyHawkResult(body=bytes(body), vault_file=True)
        if body is not None
        else TonyHawkResult(status=404)
    )


class TonyHawkHandler(HandlerBase[TonyHawkRequest]):
    _request: TonyHawkRequest
    _result: TonyHawkResult
    response: TonyHawkResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.TonyHawkRequest) -> TonyHawkResult:
        host = request.asset_host
        if host not in (wire.HOST, wire.HOST2):
            return TonyHawkResult(status=404)
        if request.operation == "upload":
            return (
                _upload(db, request)
                if host == wire.HOST
                else TonyHawkResult(status=404)
            )
        asset = storage.select_th_assets(db, {"host": host, "path": request.asset_path})
        if asset is not None:
            return TonyHawkResult(body=bytes(asset.body), motd=asset.is_motd)
        if host == wire.HOST and request.vault != "none":
            return _vault(db, request)
        return TonyHawkResult(status=404)
