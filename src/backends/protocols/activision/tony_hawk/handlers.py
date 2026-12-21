"""Tony Hawk Underground HTTP content, vault uploads and review."""

import json
import re
import base64
from dataclasses import asdict

from sqlalchemy.orm import Session

import core.contracts.activision.tony_hawk_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts import tony_hawk as wire
from core.contracts.gateway import Request
from core.contracts.activision.tony_hawk_results import TonyHawkResult

from . import data as storage
from .requests import TonyHawkRequest
from .responses import TonyHawkResponse


def _response(body: bytes, *, plain: bool) -> TonyHawkResult:
    return TonyHawkResult(
        body=body,
        headers={
            "Content-Type": (
                "text/plain; charset=windows-1252"
                if plain
                else "application/octet-stream"
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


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
                    "public_line": base64.b64encode(request.public_line).decode(),
                    "review_line": base64.b64encode(request.review_line).decode(),
                }
            ),
            "body": body,
        },
    )
    return _response(b"OK\r\n", plain=True)


def _listing(db: Session, root: str, filetype: str, published: bool) -> TonyHawkResult:
    rows = storage.select_th_uploads_listing(
        db, {"root": root, "type": filetype, "published": published}
    )
    output = bytearray()
    for row in rows:
        try:
            line = base64.b64decode(
                row.upload["public_line" if published else "review_line"], validate=True
            )
        except (ValueError, TypeError, KeyError):
            return TonyHawkResult(status=503)
        if len(output) + len(line) > wire.MAX_LIST:
            break
        output.extend(line)
    return _response(bytes(output), plain=True)


def _vault(db: Session, request: Request, path: str) -> TonyHawkResult:
    root, _, suffix = path[1:].partition("/")
    info = storage.select_th_reviewers(
        db, {"root": root, "ip": request.client_ip}
    ).one_or_none()
    if not info:
        return TonyHawkResult(status=404)
    if suffix == "Community/dir_list.txt":
        return _listing(db, root, info.filetype, True)
    if suffix == "uploads.txt":
        if not info.reviewer:
            return TonyHawkResult(status=404)
        return _listing(db, root, info.filetype, False)
    # The verifier appends the entire pending row to the URL.
    name = suffix.removeprefix("Community/").split(":", 1)[0]
    if not re.fullmatch(r"[a-zA-Z0-9.]{1,23}", name):
        return TonyHawkResult(status=404)
    body = storage.select_th_uploads_vault(
        db,
        {
            "root": root,
            "name": name,
            "type": info.filetype,
            "review": info.reviewer and not suffix.startswith("Community/"),
        },
    )
    return (
        _response(bytes(body), plain=False)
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
        try:
            host = wire.normalize_host(request.headers.get("host", ""))
        except ValueError:
            return TonyHawkResult(status=404)
        if request.path == wire.UPLOAD:
            if request.method != "POST":
                return TonyHawkResult(status=405)
            return (
                _upload(db, request)
                if host == wire.HOST
                else TonyHawkResult(status=404)
            )
        if request.method not in ("GET", "HEAD"):
            return TonyHawkResult(status=405)
        try:
            path = wire.normalize_path(request.path)
        except ValueError:
            return TonyHawkResult(status=400)
        asset = storage.select_th_assets(db, {"host": host, "path": path})
        if asset is not None:
            reply = _response(bytes(asset.body), plain=path.endswith(".txt"))
            if asset.is_motd:
                reply.headers["X-UniSpy-Motd"] = "1"
            return reply
        return (
            _vault(db, request, path)
            if host == wire.HOST
            else TonyHawkResult(status=404)
        )
