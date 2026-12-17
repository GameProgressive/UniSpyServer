"""NintendoRacingService SOAP methods and event-scoped PostgreSQL rankings."""

import base64
import time

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.mario_kart_wii_requests as fnt
from backends.library.database.gamespy import Friendlist
from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcMkwActive,
    DwcMkwCompetitions,
    DwcMkwContests,
    DwcMkwRankings,
    DwcMkwRegions,
)
from core.contracts.nintendo_wifi_connection.mario_kart_wii_results import (
    MKWRaceResult,
)

RANKINGS = {"GetTopTenRankings", "GetTenAboveRankings", "GetFriendRankings"}
ACTIONS = RANKINGS | {
    "GetRegionalData",
    "GetContestData",
    "SubmitScores",
    "SubmitGhost",
}


def _scope(
    db: Session, game: int, course: int, *, reading: bool = False
) -> tuple[int, int, int] | None:
    """Resolve direct and PAL event alias keys, rejecting conflicting locale rows."""
    if course < 32:
        return course, 0, 0
    now = int(time.time())
    rows = db.execute(
        sa.select(
            DwcMkwActive.course_id,
            DwcMkwActive.event_id,
            DwcMkwActive.active_from,
            DwcMkwActive.active_until,
            DwcMkwCompetitions.max_time_ms,
        )
        .select_from(
            sa.join(
                DwcMkwActive,
                DwcMkwCompetitions,
                sa.and_(
                    DwcMkwActive.game_id == DwcMkwCompetitions.game_id,
                    DwcMkwActive.competition_id == DwcMkwCompetitions.competition_id,
                ),
            )
        )
        .where(
            sa.and_(
                (DwcMkwActive.game_id == sa.bindparam("game")),
                sa.or_(
                    (DwcMkwActive.course_id == sa.bindparam("course")),
                    (DwcMkwActive.event_id == sa.bindparam("alias")),
                ),
            )
        )
        .with_for_update(read=True, of=[DwcMkwActive, DwcMkwCompetitions]),
        {"game": game, "course": course, "alias": course - 63 if reading else 0},
    ).all()
    if not rows:
        return course, 0, 0
    scopes = set()
    for key, event, start, end, limit in rows:
        if reading:
            scopes.add((key, event, 0) if start <= now else None)
        elif start <= now and (end is None or now < end):
            scopes.add((key, event, limit))
    if not scopes:
        return course, 0, 0
    return scopes.pop() if len(scopes) == 1 else None


def _submit(db: Session, command: fnt.RaceCommand) -> None:
    game, region = command.game_id, command.region_id
    profile, mode = command.profile_id, command.score_mode
    if not profile or not game or not command.scores:
        raise ValueError
    scores = [
        (entry.course_id, entry.time_ms, entry.player) for entry in command.scores
    ]
    event = 0
    if mode:
        scope = _scope(db, game, scores[0][0])
        if not scope or not scope[1]:
            raise ValueError
        key, event, limit = scope
        if any(
            course != key or (limit and score >= limit) for course, score, _ in scores
        ):
            raise ValueError
    # Validate the complete batch before writing. A faster score invalidates
    # the previous SAKE ghost reference, a tie leaves it in place.
    incoming = pg.insert(DwcMkwRankings).values(
        {
            "game_id": sa.bindparam("game"),
            "region_id": sa.bindparam("region"),
            "course_id": sa.bindparam("course"),
            "event_id": sa.bindparam("event"),
            "profile_id": sa.bindparam("profile"),
            "time_ms": sa.bindparam("score"),
            "user_data": sa.bindparam("data"),
        }
    )
    db.execute(
        incoming.on_conflict_do_update(
            index_elements=[
                "game_id",
                "region_id",
                "course_id",
                "event_id",
                "profile_id",
            ],
            set_={
                "time_ms": incoming.excluded.time_ms,
                "user_data": incoming.excluded.user_data,
                "ghost_file": sa.null(),
                "updated_at": sa.func.now(),
            },
            where=(incoming.excluded.time_ms < DwcMkwRankings.time_ms),
        ).execution_options(dml_strategy="orm"),
        [
            {
                "game": game,
                "region": region,
                "course": course,
                "profile": profile,
                "score": score,
                "data": data,
                "event": event,
            }
            for course, score, data in sorted(scores, key=lambda entry: entry[0])
        ],
    )


def _ghost(db: Session, command: fnt.RaceCommand) -> None:
    game, region, course = command.game_id, command.region_id, command.course_id
    profile, file_id, score = command.profile_id, command.file_id, command.score
    scope = _scope(db, game, course)
    if (
        not all((game, profile, file_id, score))
        or not scope
        or (scope[2] and score >= scope[2])
    ):
        raise ValueError
    if not db.scalar(
        sa.update(DwcMkwRankings)
        .values({"ghost_file": sa.bindparam("p_file")})
        .where(
            sa.and_(
                (DwcMkwRankings.game_id == sa.bindparam("p_game")),
                (DwcMkwRankings.region_id == sa.bindparam("p_region")),
                (DwcMkwRankings.course_id == sa.bindparam("p_course")),
                (DwcMkwRankings.event_id == sa.bindparam("p_event")),
                (DwcMkwRankings.profile_id == sa.bindparam("p_profile")),
                (DwcMkwRankings.time_ms == sa.bindparam("p_score")),
            )
        )
        .returning(DwcMkwRankings.profile_id)
        .execution_options(synchronize_session=False),
        {
            f"p_{k}": v
            for k, v in {
                "file": file_id,
                "game": game,
                "region": region,
                "course": course,
                "event": scope[1],
                "profile": profile,
                "score": score,
            }.items()
        },
    ):
        raise ValueError


def _rankings(db: Session, command: fnt.RaceCommand, result: dict) -> None:
    game, region, course = command.game_id, command.region_id, command.course_id
    profile, action = command.profile_id, command.command_name
    scope = _scope(db, game, course, reading=True)
    rows = []
    if scope:
        # Calculate worldwide/regional positions before narrowing the result
        # to friends or to a window around the requesting profile.
        ranked_cte = (
            sa.select(
                DwcMkwRankings.profile_id,
                sa.func.row_number()
                .over(
                    order_by=[
                        DwcMkwRankings.time_ms,
                        DwcMkwRankings.updated_at,
                        DwcMkwRankings.profile_id,
                    ]
                )
                .label("position"),
                DwcMkwRankings.time_ms,
                DwcMkwRankings.user_data,
            )
            .select_from(DwcMkwRankings)
            .where(
                sa.and_(
                    (DwcMkwRankings.game_id == sa.bindparam("game")),
                    (DwcMkwRankings.region_id == sa.bindparam("region")),
                    (DwcMkwRankings.course_id == sa.bindparam("course")),
                    (DwcMkwRankings.event_id == sa.bindparam("event")),
                )
            )
            .cte("ranked")
        )
        rows = db.execute(
            sa.select(
                ranked_cte.c.profile_id,
                ranked_cte.c.position,
                ranked_cte.c.time_ms,
                ranked_cte.c.user_data,
            )
            .select_from(ranked_cte)
            .where(
                sa.or_(
                    sa.and_(
                        (sa.bindparam("action") == sa.literal("GetTopTenRankings")),
                        (ranked_cte.c.position <= sa.literal(10)),
                    ),
                    sa.and_(
                        (sa.bindparam("action") == sa.literal("GetTenAboveRankings")),
                        (
                            sa.func.abs(
                                ranked_cte.c.position
                                - sa.select(ranked_cte.c.position)
                                .select_from(ranked_cte)
                                .where(
                                    ranked_cte.c.profile_id == sa.bindparam("profile")
                                )
                                .scalar_subquery()
                            )
                            <= sa.literal(10)
                        ),
                    ),
                    sa.and_(
                        (sa.bindparam("action") == sa.literal("GetFriendRankings")),
                        sa.or_(
                            (ranked_cte.c.profile_id == sa.bindparam("profile")),
                            ranked_cte.c.profile_id.in_(
                                sa.select(Friendlist.target_id)
                                .select_from(Friendlist)
                                .where(Friendlist.profile_id == sa.bindparam("profile"))
                            ),
                        ),
                    ),
                )
            )
            .order_by(ranked_cte.c.position),
            {
                "game": game,
                "region": region,
                "course": scope[0],
                "event": scope[1],
                "action": action,
                "profile": profile,
            },
        ).all()
    result["rankings"] = [
        {
            "ownerid": player,
            "rank": position,
            "time": score,
            "userdata": base64.b64encode(info).decode(),
        }
        for player, position, score, info in rows
    ]


def _run(db: Session, command: fnt.RaceCommand, result: dict) -> None:
    if command.invalid_fields:
        raise ValueError
    action, game = command.command_name, command.game_id
    if action == "GetRegionalData":
        regions = db.execute(
            sa.select(DwcMkwRegions.region_id, DwcMkwRegions.region_name)
            .select_from(DwcMkwRegions)
            .where(DwcMkwRegions.game_id == sa.bindparam("game"))
            .order_by(DwcMkwRegions.region_id),
            {"game": game},
        ).all() or [(0, "Worldwide")]
        result["regions"] = [
            {"regionid": number, "regionname": name} for number, name in regions
        ]
        return
    region = command.region_id
    if action == "SubmitScores":
        _submit(db, command)
        return
    course = command.course_id
    if action == "GetContestData":
        record = db.execute(
            sa.select(
                DwcMkwContests.contest_message,
                DwcMkwContests.special_message,
                DwcMkwContests.ghosts,
            )
            .select_from(DwcMkwContests)
            .where(
                sa.and_(
                    (DwcMkwContests.game_id == sa.bindparam("game")),
                    (DwcMkwContests.region_id == sa.bindparam("region")),
                    (DwcMkwContests.course_id == sa.bindparam("course")),
                )
            ),
            {"game": game, "region": region, "course": course},
        ).first()
        if not record:
            raise ValueError
        result.update(
            contestmessage=record.contest_message,
            specialmessage=record.special_message,
            ghosts=record.ghosts,
        )
    elif action == "SubmitGhost":
        _ghost(db, command)
    else:
        _rankings(db, command, result)


def soap(db: Session, request: fnt.MKWRaceRequest) -> MKWRaceResult:
    command = request.command
    if command.malformed:
        return MKWRaceResult(status=400, body=b"invalid soap body")
    action = command.command_name
    header = request.headers.get("soapaction", "").strip().strip('"').rsplit("/", 1)[-1]
    if action not in ACTIONS or (header in ACTIONS and header != action):
        return MKWRaceResult(status=400, body=b"missing or unsupported SOAPAction")
    result = {}
    try:
        with db.begin_nested():
            _run(db, command, result)
        code = 0
    except ValueError:
        code = 7
    except SQLAlchemyError:
        code = 6
    return MKWRaceResult(command_name=action, code=code, **(result if not code else {}))
