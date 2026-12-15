"""NintendoRacingService SOAP methods and event-scoped PostgreSQL rankings."""

import base64
import re
import time
from xml.etree import ElementTree as ET

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.contracts.dwc.http import Request, Response

from .formats import validate_mii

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
        text("""
        SELECT a.course_id,a.event_id,a.active_from,a.active_until,c.max_time_ms
        FROM dwc.mkw_active a JOIN dwc.mkw_competitions c USING (game_id,competition_id)
        WHERE a.game_id=:game AND (a.course_id=:course OR a.event_id=:alias)
        FOR SHARE OF a,c
    """),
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


def _submit(db: Session, node: ET.Element, game: int, region: int) -> None:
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
        data = base64.b64decode(
            entry.findtext("playerinfobase64", "").strip(), validate=True
        )
        if not score or len(data) != 80 or data[76] > 3:
            raise ValueError
        validate_mii(data[:76])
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
    db.execute(
        text("""
        INSERT INTO dwc.mkw_rankings AS previous
          (game_id,region_id,course_id,event_id,profile_id,time_ms,user_data)
        VALUES (:game,:region,:course,:event,:profile,:score,:data)
        ON CONFLICT (game_id,region_id,course_id,event_id,profile_id)
        DO UPDATE SET time_ms=excluded.time_ms,user_data=excluded.user_data,ghost_file=NULL,updated_at=now()
        WHERE excluded.time_ms<previous.time_ms
    """),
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
        text("""
        UPDATE dwc.mkw_rankings SET ghost_file=:file
        WHERE game_id=:game AND region_id=:region AND course_id=:course
          AND event_id=:event AND profile_id=:profile AND time_ms=:score
        RETURNING profile_id
    """),
        {
            "file": file_id,
            "game": game,
            "region": region,
            "course": course,
            "event": scope[1],
            "profile": profile,
            "score": score,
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
        rows = db.execute(
            text("""
            WITH ranked AS (
                SELECT profile_id, row_number() OVER (ORDER BY time_ms,updated_at,profile_id) AS position,
                       time_ms,user_data
                FROM dwc.mkw_rankings
                WHERE game_id=:game AND region_id=:region AND course_id=:course AND event_id=:event
            )
            SELECT * FROM ranked WHERE
                (:action='GetTopTenRankings' AND position<=10)
                OR (:action='GetTenAboveRankings' AND
                    abs(position-(SELECT position FROM ranked WHERE profile_id=:profile))<=10)
                OR (:action='GetFriendRankings' AND (profile_id=:profile OR profile_id IN
                    (SELECT target_id FROM gamespy.friend_list WHERE profile_id=:profile)))
            ORDER BY position
        """),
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


def _run(db: Session, node: ET.Element, result: ET.Element) -> None:
    action = node.tag
    if action == "SubmitScores" and (nested := node.find("gameData")) is not None:
        node = nested
    game = _number(node, "gameid")
    if action == "GetRegionalData":
        regions = db.execute(
            text(
                "SELECT region_id,region_name FROM dwc.mkw_regions WHERE game_id=:game ORDER BY region_id"
            ),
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
        _submit(db, node, game, region)
        return
    course = _number(node, "courseid")
    if action == "GetContestData":
        record = db.execute(
            text("""
            SELECT contest_message,special_message,ghosts FROM dwc.mkw_contests
            WHERE game_id=:game AND region_id=:region AND course_id=:course
        """),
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


def soap(db: Session, request: Request) -> Response:
    try:
        body = request.body.decode()
        if "<!DOCTYPE" in body or "\x00" in body:
            raise ValueError
        document = ET.fromstring(body)
    except (ET.ParseError, ValueError):
        return Response(status=400, body=b"invalid soap body")
    nodes = []
    for element in document.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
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
            _run(db, node, result)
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
