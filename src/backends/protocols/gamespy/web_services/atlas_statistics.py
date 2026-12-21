"""Query the authenticated title's standings, ranking before filtering by ID."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backends.library.database.atlas import AtlasStatistic as Stat
from backends.library.database.atlas import AtlasStatQuery
from core.contracts.web_services.altas.statistics import (
    SCOPES,
    Standing,
    StatisticsRequest,
    StatisticsResult,
    StatsQuery,
)

from .data import profile_for
from .submission import certificate_profile


def standings(
    db: Session, request: StatisticsRequest, query: StatsQuery, token: str
) -> StatisticsResult:
    action = request.command_name
    params = request.request_dict
    if params.get("certificate_present"):
        profile = certificate_profile(db, params, query.gameid)
    else:
        profile = profile_for(db, query.gameid, token) if token else None
    if not profile:
        return StatisticsResult(action=action, outcome="unauthorized")
    scope = SCOPES[action]
    category = "Overall"
    if query.queryid is not None:
        binding = db.get(AtlasStatQuery, (query.gameid, query.version, query.queryid))
        if binding is None:
            return StatisticsResult(action=action, outcome="unknown_query")
        if binding.scope != scope:
            return StatisticsResult(action=action, outcome="wrong_scope")
        category = binding.category
    ids, offset, size = query.owner_ids, query.offset, query.limit
    if scope == "Game" and (ids != [0] or offset or size != 1):
        raise ValueError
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
            return StatisticsResult(
                action=request.command_name, outcome="unknown_query"
            )
        parsed = StatsQuery.model_validate(query)
        token = request.session_token
        return standings(session, request, parsed, token or "")
    except (TypeError, ValueError):
        return StatisticsResult(action=request.command_name, outcome="invalid")
