"""Medius Universe Information Server."""

from core.settings import runtime_options
import hmac
import json
from urllib.parse import unquote

from sqlalchemy.engine import Row
from sqlalchemy.orm import Session

import core.contracts.sony_computer_entertainment.medius_universe_information_server_requests as fnt
from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.sony_computer_entertainment.medius import Channel, load
from core.contracts.sony_computer_entertainment import (
    medius_universe_information_server_commands as api,
)
from core.contracts.sony_computer_entertainment.commands import Reply as Response
from core.contracts.sony_computer_entertainment.commands import record

from . import data as storage
from . import requests as req
from . import responses as res
from .catalog import announcements, handle_app, world_status

_COLUMNS = {10684: "uya_stats", 10724: "killzone_stats", 10444: "killzone_stats"}


def _json(data: object) -> Response:
    return Response(
        body=json.dumps(data, separators=(",", ":")).encode(),
        headers={"content-type": "application/json"},
    )


def _one(row: Row | None) -> Response:
    return _json(row._asdict()) if row else Response(status=404)


def _uint(value: str, limit: int = 2**31 - 1) -> int:
    if not value.isascii() or not value.isdecimal() or int(value) > limit:
        raise ValueError("Out of range")
    return int(value)


def _stats(
    db: Session, request: fnt.RequestBase, account: int, query: dict[str, str]
) -> Response:
    if request.method == "POST":
        if request.command.oversized:
            return Response(status=413)
        data = request.command.stats
        if not isinstance(data, dict):
            return Response(status=400)
        app = data.get("app_id")
        stats = data.get("wide_stats")
        if (
            type(app) is not int
            or app not in _COLUMNS
            or not isinstance(stats, list)
            or any(type(x) is not int or not -(2**31) <= x < 2**31 for x in stats)
        ):
            return Response(status=400)
        column = _COLUMNS[app]
        row = storage.insert_muis_player_stats(
            db, column, {"id": account, "stats": stats}
        )
        return Response(status=204 if row else 404)
    app = _uint(query["app_id"])
    if app not in _COLUMNS:
        return Response(status=404)
    stats = storage.select_muis_player_stats(db, _COLUMNS, app, {"id": account})
    if stats is None:
        return Response(status=404)
    return _json({"accountid": account, "app_id": app, "wide_stats": stats})


def _ranking(db: Session, query: dict[str, str], around: str | None) -> Response:
    app = _uint(query["app_id"])
    index = _uint(query["stat_index"], 2**31 - 2)
    column = _COLUMNS.get(app)
    if not column:
        return Response(status=404 if around else 400)
    account = _uint(around) if around else None
    size = 10 if around else _uint(query.get("size", "10"), 1000)
    start = 1 if around else _uint(query.get("start", "1"))
    # Keep total and rank bounds in the same snapshot, even for an empty page.
    rows = storage.with_muis_player_stats(
        db, column, {"idx": index + 1, "account": account, "start": start, "size": size}
    ).all()
    if rows[0].first_rank is None:
        return Response(status=404)
    entries = [
        {
            "rank": r.rank,
            "accountid": r.accountid,
            "account_name": r.account_name,
            "stat_value": r.stat_value,
        }
        for r in rows
        if r.rank is not None
    ]
    return _json(
        {"app_id": app, "stat_index": index, "total": rows[0].total, "entries": entries}
    )


class ServiceHandler(HandlerBase[req.RequestBase]):
    _request: req.RequestBase
    _result: api.Reply
    response: DataResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        reply = self.run(self._session, self._request.data)
        self._result = (
            type(self)
            .__annotations__["_result"]
            .model_validate(reply, from_attributes=True)
        )

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        channel = load(db, request, "muis")
        if not channel.established:
            return Response(close=True)

        try:
            result = self.execute(db, request, channel, request.command.payload)
        except ValueError:
            channel.drop(db)
            return Response(close=True)
        channel.save(db)
        return result

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: bytes
    ) -> Response:
        raise NotImplementedError


class HttpHandler(ServiceHandler):
    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        if request.method not in ("GET", "HEAD", "POST"):
            return Response(status=405)
        token = runtime_options.get("UNISPY_MUIS_HTTP_TOKEN", "").strip()
        if not token:
            return Response(status=503)
        auth = request.headers.get("authorization", "")
        if not hmac.compare_digest(auth.encode(), b"Bearer " + token.encode()):
            return Response(status=401, headers={"www-authenticate": "Bearer"})
        if request.method == "POST" and request.command.operation != "UpdateStats":
            return Response(status=405)
        try:
            query = request.command.parameters
            if query is None:
                raise ValueError
            return self.http(db, request, request.path.split("/"), query)
        except (ValueError, KeyError, RecursionError):
            return Response(status=400)

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        raise NotImplementedError


class ConnectHandler(ServiceHandler):
    _request: req.ConnectRequest
    _result: api.ConnectResult
    response: res.ConnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        ch = load(db, request, "muis")
        ch.save(db)
        return api.Reply(client_index=ch.client_index, count=ch.count)


class DisconnectHandler(ServiceHandler):
    _request: req.DisconnectRequest
    _result: api.DisconnectResult
    response: res.DisconnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        ch = load(db, request, "muis")
        ch.drop(db)
        return Response()


class KeepAliveHandler(ServiceHandler):
    _request: req.KeepAliveRequest
    _result: api.KeepAliveResult
    response: res.KeepAliveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        load(db, request, "muis")
        return Response()


class AuthorizeHandler(ServiceHandler):
    _request: req.AuthorizeRequest
    _result: api.AuthorizeResult
    response: res.AuthorizeResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        ch = load(db, request, "muis")
        if ch.established:
            return Response(close=True)
        ch.established = True
        ch.app_id = request.command.app_id
        ch.version = request.command.version
        result = Response()
        ch.save(db)
        return result


class EchoHandler(ServiceHandler):
    _request: req.EchoRequest
    _result: api.EchoResult
    response: res.EchoResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: bytes
    ) -> Response:
        return Response(records=[record(5, payload)])


class GetUniverseInformationHandler(ServiceHandler):
    _request: req.GetUniverseInformationRequest
    _result: api.GetUniverseInformationResult
    response: res.GetUniverseInformationResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: bytes
    ) -> Response:
        return Response(
            records=[
                record(10, item)
                for item in handle_app(db, ch, request, request.command.application)
            ]
        )


class GetStatsHandler(HttpHandler):
    _request: req.GetStatsRequest
    _result: api.GetStatsResult
    response: res.GetStatsResponse

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        return _stats(db, request, _uint(path[2]), query)


class UpdateStatsHandler(HttpHandler):
    _request: req.UpdateStatsRequest
    _result: api.UpdateStatsResult
    response: res.UpdateStatsResponse

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        return _stats(
            db,
            request,
            _uint(path[2]),
            query,
        )


class GetAccountHandler(HttpHandler):
    _request: req.GetAccountRequest
    _result: api.GetAccountResult
    response: res.GetAccountResponse

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        return _one(
            storage.select_mas_accounts(db, {"id": _uint(path[2])}).one_or_none()
        )


class FindAccountHandler(HttpHandler):
    _request: req.FindAccountRequest
    _result: api.FindAccountResult
    response: res.FindAccountResponse

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        name = unquote(path[3])
        if "\0" in name:
            return Response(status=400)
        return _one(storage.select_mas_accounts_http(db, {"name": name}).one_or_none())


class GetLeaderboardHandler(HttpHandler):
    _request: req.GetLeaderboardRequest
    _result: api.GetLeaderboardResult
    response: res.GetLeaderboardResponse

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        return _ranking(db, query, path[4] if len(path) > 4 else None)


class GetClanHandler(HttpHandler):
    _request: req.GetClanRequest
    _result: api.GetClanResult
    response: res.GetClanResponse

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        return _one(
            storage.select_muis_clan_members_http(
                db, {"clan": _uint(path[2])}
            ).one_or_none()
        )


class GetClanMembersHandler(HttpHandler):
    _request: req.GetClanMembersRequest
    _result: api.GetClanMembersResult
    response: res.GetClanMembersResponse

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        return _json(
            [
                row._asdict()
                for row in storage.select_muis_clan_members(
                    db, {"clan": _uint(path[2])}
                )
            ]
        )


class AnnouncementsHandler(HttpHandler):
    _request: req.AnnouncementsRequest
    _result: api.AnnouncementsResult
    response: res.AnnouncementsResponse

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        return _json(
            [row._asdict() for row in announcements(db, _uint(query["app_id"]))]
        )


class UniverseStatusHandler(HttpHandler):
    _request: req.UniverseStatusRequest
    _result: api.UniverseStatusResult
    response: res.UniverseStatusResponse

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        return _json(world_status(db, _uint(query["app_id"])))


class UnknownResourceHandler(HttpHandler):
    _request: req.UnknownResourceRequest
    _result: api.UnknownResourceResult
    response: res.UnknownResourceResponse

    def http(
        self,
        db: Session,
        request: fnt.RequestBase,
        path: list[str],
        query: dict[str, str],
    ) -> Response:
        return Response(status=404)
