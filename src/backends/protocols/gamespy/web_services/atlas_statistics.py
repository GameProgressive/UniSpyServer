"""Query the authenticated title's standings, ranking before filtering by ID."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backends.library.database.atlas import AtlasStatistic as Stat
from backends.library.database.atlas import AtlasStatQuery
from core.contracts.web_services.altas.statistics import (
    SCOPES,
    Scope,
    Standing,
    StatisticsRequest,
    StatisticsResult,
    StatsQuery,
)

from .data import profile_for
from .submission import certificate_profile


def _selection(
    scope: Scope, params: dict[str, str]
) -> tuple[list[int] | None, int, int]:
    if scope == "Game":
        if params:
            raise ValueError("Global game stats have no parameters")
        return [0], 0, 1
    key = "teamid" if scope == "Team" else "profileid"
    if set(params) == {key} or set(params) == {key + "s"}:
        raw = next(iter(params.values()))
        if len(raw) > 16384:
            raise ValueError("Owner list too long")
        ids = raw.split(",")
        if len(ids) > (1 if key in params else 1000):
            raise ValueError("Too many owners")
        owners = [int(value) for value in ids]
        if not all(0 <= value <= 4294967295 for value in owners):
            raise ValueError("Invalid owner")
        return owners, 0, len(owners)
    if params and params.keys() != {"pageindex", "pagesize"}:
        raise ValueError("Missing or unsupported page parameters")
    page, size = int(params.get("pageindex", "1")), int(params.get("pagesize", "100"))
    if not 1 <= page <= 4294967295 or not 1 <= size <= 1000:
        raise ValueError("Invalid page")
    return None, (page - 1) * size, size


def standings(
    db: Session, request: StatisticsRequest, query: StatsQuery, token: str
) -> StatisticsResult:
    action = request.command_name
    params = request.request_dict
    if "authcertificate" in params or "authproof" in params:
        profile = certificate_profile(
            db,
            {
                "certificate": params.get("authcertificate"),
                "proof": params.get("authproof"),
            },
            query.gameid,
        )
    else:
        profile = profile_for(db, query.gameid, token) if token else None
    if not profile:
        return StatisticsResult(action=action, status=90)
    scope = SCOPES[action]
    category = "Overall"
    if query.queryid is not None:
        binding = db.get(AtlasStatQuery, (query.gameid, query.version, query.queryid))
        if binding is None:
            return StatisticsResult(action=action, status=102)
        if binding.scope != scope:
            return StatisticsResult(action=action, status=101)
        category = binding.category
    ids, offset, size = _selection(scope, query.parameters)
    ranked = (
        select(
            Stat.owner_id,
            Stat.played,
            Stat.wins,
            Stat.losses,
            Stat.draws,
            Stat.disconnects,
            Stat.desyncs,
            Stat.rating,
            func.rank()
            .over(order_by=(Stat.rating.desc(), Stat.wins.desc()))
            .label("rank"),
        )
        .where(
            Stat.game_id == query.gameid,
            Stat.version == query.version,
            Stat.category == category,
            Stat.scope == scope,
        )
        .subquery()
    )
    stmt = (
        select(ranked)
        .order_by(ranked.c.rank, ranked.c.owner_id)
        .offset(offset)
        .limit(size)
    )
    if ids is not None:
        stmt = stmt.where(ranked.c.owner_id.in_(ids))
    rows = [Standing.model_validate(row) for row in db.execute(stmt).mappings()]
    return StatisticsResult(action=action, category=category, rows=rows)


def statistics(request: StatisticsRequest, session: Session) -> StatisticsResult:
    query = request.request_dict
    try:
        if "queryid" in query and not query["queryid"]:
            return StatisticsResult(action=request.command_name, status=102)
        parsed = StatsQuery.model_validate(query)
        headers = request.raw_request.headers or {}
        token = {k.lower(): v for k, v in headers.items()}.get("sessiontoken")
        if token is not None and not isinstance(token, str):
            return StatisticsResult(action=request.command_name, status=90)
        return standings(session, request, parsed, token or "")
    except (TypeError, ValueError):
        return StatisticsResult(action=request.command_name, status=2)
