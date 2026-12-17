"""Public website routes over the shared listener, with separate claims authentication."""

import hashlib
import json
import re
from datetime import UTC, datetime
from urllib.parse import unquote

from sqlalchemy.orm import Session

import core.contracts.public_api.service_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.public_api import catalog, claims, stats
from core.contracts.gateway import Request
from core.contracts.public_api.service_results import CatalogResult

from . import data as storage
from .requests import CatalogRequest
from .responses import CatalogResponse

_PUBLIC = {"Access-Control-Allow-Origin": "*", "Access-Control-Expose-Headers": "ETag"}


def _json(status, data, private=False):
    return CatalogResult(
        status=status,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Cache-Control": "no-store",
            **({} if private else _PUBLIC),
        },
        body=b""
        if data is None
        else json.dumps(
            data, default=datetime.isoformat, ensure_ascii=False, separators=(",", ":")
        ).encode(),
    )


def _events(db: Session, request: Request):
    row = storage.select_games(db).one()
    version = hashlib.sha256(repr(tuple(row)).encode()).hexdigest()[:24]
    last = request.headers.get("last-event-id", "")
    if not last:
        body = "event: ready\ndata: {}"
    elif last == version:
        body = ": heartbeat"
    else:
        body = 'event: change\ndata: {"topics":["games","gamespy","sc","mkw","runtime","website"]}'
    return CatalogResult(
        headers={
            **_PUBLIC,
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
            "ETag": f'"{version}"',
        },
        body=f"retry: 5000\nid: {version}\n{body}\n\n".encode(),
    )


class CatalogHandler(HandlerBase[CatalogRequest]):
    _request: CatalogRequest
    _result: CatalogResult
    response: CatalogResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.CatalogRequest) -> CatalogResult:
        path = request.path
        private = path.startswith("/v1/claims")
        now = datetime.now(UTC)
        try:
            params = request.command.parameters()
            query = dict(params)
            if len(query) != len(params):
                raise ValueError
            if match := re.fullmatch(r"/v1/claims(?:/([0-9]+))?", path):
                status, data = claims.handle(db, request, query, match[1])
                return _json(status, data, True)
            if request.method == "OPTIONS" and not private:
                return CatalogResult(
                    status=204,
                    headers={
                        **_PUBLIC,
                        "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
                        "Access-Control-Allow-Headers": "Last-Event-ID",
                    },
                )
            if request.method not in ("GET", "HEAD"):
                return _json(405, {"error": "method_not_allowed"}, private)
            if path == "/healthz":
                return _json(200, {"status": "ok"})
            if path == "/v1/events":
                return _events(db, request)
            if path == "/v1/players/countries":
                return _json(200, stats.countries(db, True))
            if match := re.fullmatch(
                r"/v1/leaderboards/([^/]+)(?:/players/([^/]+))?", path
            ):
                result = stats.leaderboard(
                    db, unquote(match[1]).lower(), match[2], query
                )
                return (
                    _json(200, result)
                    if result
                    else _json(404, {"error": "no_leaderboard", "slug": match[1]})
                )
            if match := re.fullmatch(r"/v1/(games|servers)(?:/([^/]+))?", path):
                kind = match[1]
                key = unquote(match[2]).lower() if match[2] else None
                entries = (catalog.games if kind == "games" else catalog.servers)(
                    db, key
                )
                if key is not None:
                    return (
                        _json(200, entries[0])
                        if entries
                        else _json(404, {"error": "unknown_" + kind[:-1]})
                    )
                return _json(200, {kind: entries, "generatedAt": now})
            if path == "/v1/stats/overview":
                output = stats.overview(db)
            elif path == "/v1/stats/regions":
                output = stats.countries(db, False)
            elif path == "/v1/competitions":
                output = stats.competitions(db, now)
            else:
                return _json(404, {"error": "not_found"}, private)
            return _json(200, {**output, "generatedAt": now})
        except (ValueError, OverflowError):
            return _json(400, {"error": "invalid_request"}, private)
