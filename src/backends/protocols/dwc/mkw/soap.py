"""NintendoRacingService SOAP methods and event-scoped PostgreSQL rankings."""

import base64
import re
import time
from xml.etree import ElementTree as ET

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.dwc.mkw_requests as fnt
from backends.library.database.gamespy import Friendlist
from backends.library.database.protocols.dwc import (
    DwcMkwActive,
    DwcMkwCompetitions,
    DwcMkwContests,
    DwcMkwRankings,
    DwcMkwRegions,
)
from core.contracts.dwc.http import Response

RANKINGS = {"GetTopTenRankings", "GetTenAboveRankings", "GetFriendRankings"}
ACTIONS = RANKINGS | {
    "GetRegionalData",
    "GetContestData",
    "SubmitScores",
    "SubmitGhost",
}
NAMESPACE = "http://gamespy.net/RaceService/"
ENVELOPE = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
    'xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
    "<soap:Body>"
)


def _number(node: ET.Element, name: str, default: int | None = None) -> int:
    raw = node.findtext(name)
    if raw is None and default is not None:
        return default
    if (
        raw is None
        or not re.fullmatch(r"[0-9]{1,10}", raw.strip())
        or int(raw) > 0xFFFFFFFF
    ):
        raise ValueError
    return int(raw)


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


def _submit(
    db: Session, node: ET.Element, game: int, region: int, players: list[bytes | None]
) -> None:
    profile = _number(node, "profileid")
    mode = _number(node, "scoremode", 0)
    entries = node.findall("ScoreDatas/ScoreData") or node.findall(
        "scoredatas/ScoreData"
    )
    if not profile or not game or mode > 1 or not 1 <= len(entries) <= 256:
        raise ValueError
    scores = []
    for entry in entries:
        course = _number(entry, "courseid")
        score = _number(entry, "time")
        index = int(entry.findtext("playerinfobase64", ""))
        if not 0 <= index < len(players):
            raise ValueError
        data = players[index]
        if not score or data is None or len(data) != 80:
            raise ValueError
        scores.append((course, score, data))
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


def _ghost(db: Session, node: ET.Element, game: int, region: int, course: int) -> None:
    profile = _number(node, "profileid")
    file_id = _number(node, "fileid")
    score = _number(node, "score")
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


def _rankings(
    db: Session,
    node: ET.Element,
    game: int,
    region: int,
    course: int,
    result: ET.Element,
) -> None:
    profile = 0 if node.tag == "GetTopTenRankings" else _number(node, "profileid")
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
                "action": node.tag,
                "profile": profile,
            },
        ).all()
    array = ET.SubElement(result, "dataArray")
    ET.SubElement(array, "numrecords").text = str(len(rows))
    data = ET.SubElement(array, "data")
    for player, position, score, info in rows:
        row = ET.SubElement(data, "RankingData")
        ET.SubElement(row, "ownerid").text = str(player)
        ET.SubElement(row, "rank").text = str(position)
        ET.SubElement(row, "time").text = str(score)
        ET.SubElement(row, "userdata").text = base64.b64encode(info).decode()


def _run(
    db: Session, node: ET.Element, result: ET.Element, players: list[bytes | None]
) -> None:
    action = node.tag
    if action == "SubmitScores" and (nested := node.find("gameData")) is not None:
        node = nested
    game = _number(node, "gameid")
    if action == "GetRegionalData":
        regions = db.execute(
            sa.select(DwcMkwRegions.region_id, DwcMkwRegions.region_name)
            .select_from(DwcMkwRegions)
            .where(DwcMkwRegions.game_id == sa.bindparam("game"))
            .order_by(DwcMkwRegions.region_id),
            {"game": game},
        ).all() or [(0, "Worldwide")]
        ET.SubElement(result, "regioncount").text = str(len(regions))
        array = ET.SubElement(result, "regionDataArray")
        for number, name in regions:
            row = ET.SubElement(array, "RegionData")
            ET.SubElement(row, "regionid").text = str(number)
            ET.SubElement(row, "regionname").text = name
        return
    region = _number(node, "regionid")
    if action == "SubmitScores":
        _submit(db, node, game, region, players)
        return
    course = _number(node, "courseid")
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
        ET.SubElement(result, "contestmessage").text = record.contest_message
        ET.SubElement(result, "specialmessage").text = record.special_message
        ET.SubElement(result, "ghostcount").text = str(len(record.ghosts))
        array = ET.SubElement(result, "contestGhostDataArray")
        for ghost in record.ghosts:
            row = ET.SubElement(array, "ContestGhostData")
            for tag, key in (
                ("profileid", "profile_id"),
                ("courseid", "course_id"),
                ("level", "level"),
                ("rawdata", "raw_data_hex"),
            ):
                ET.SubElement(row, tag).text = str(ghost[key])
    elif action == "SubmitGhost":
        _ghost(db, node, game, region, course)
    else:
        _rankings(db, node, game, region, course, result)


def soap(db: Session, request: fnt.MKWRaceRequest) -> Response:
    try:
        document = request.command.operation()
    except (ET.ParseError, ValueError):
        return Response(status=400, body=b"invalid soap body")
    nodes = []
    for element in document.iter():
        if element.tag in ACTIONS:
            nodes.append(element)
    header = request.headers.get("soapaction", "").strip().strip('"').rsplit("/", 1)[-1]
    if len(nodes) != 1 or (header in ACTIONS and header != nodes[0].tag):
        return Response(status=400, body=b"missing or unsupported SOAPAction")
    node = nodes[0]
    action = node.tag
    response = ET.Element(
        "RankingDataResponse" if action in RANKINGS else action + "Response",
        xmlns=NAMESPACE,
    )
    result = (
        response if action in RANKINGS else ET.SubElement(response, action + "Result")
    )
    code = result if action == "SubmitGhost" else ET.SubElement(result, "responseCode")
    try:
        with db.begin_nested():
            _run(db, node, result, request.command.players)
        code.text = "0"
    except ValueError:
        code.text = "7"
    except SQLAlchemyError:
        code.text = "6"
    xml = (
        ENVELOPE
        + ET.tostring(response, encoding="unicode", short_empty_elements=False)
        + "</soap:Body></soap:Envelope>"
    )
    return Response(
        body=xml.encode(), headers={"content-type": "text/xml; charset=utf-8"}
    )
