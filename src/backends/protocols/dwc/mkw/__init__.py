"""RaceService routes and bearer-protected score and event provisioning."""

import base64
import json
import os
import re
import time
from email.utils import formatdate, parsedate_to_datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.dwc.admin import authorized
from core.contracts.dwc.http import Request, Response

from . import formats
from .mail import build_mail, message_type
from .soap import soap

SOAP_PATH = "/RaceService/NintendoRacingService.asmx"
ADMIN = "/internal/mkw-race/"
TOKEN = "UNISPY_MKW_RACE_INTERNAL_TOKEN"
DOWNLOAD = re.compile(
    r"(maindl|messagedl)_([A-Za-z0-9-]{1,16})_([A-Za-z0-9-]{1,16})\.ashx"
)


def _download(db: Session, request: Request) -> Response:
    name = request.path.removeprefix("/raceservice/")
    match = DOWNLOAD.fullmatch(name)
    if not match:
        return Response(status=404)
    game = int(os.getenv("UNISPY_MKW_RACE_DOWNLOAD_GAME_ID", "1687"))
    if match[1] == "messagedl":
        row = db.execute(
            text("""
            SELECT payload,content_type,updated_at FROM dwc.mkw_downloads
            WHERE game_id=:game AND file_name=:name
        """),
            {"game": game, "name": name},
        ).first()
        if not row:
            return Response(status=404)
        modified = int(row.updated_at.timestamp())
        headers = {"last-modified": formatdate(modified, usegmt=True)}
        if since := request.headers.get("if-modified-since"):
            try:
                if parsedate_to_datetime(since).timestamp() >= modified:
                    return Response(status=304, headers=headers)
            except (ValueError, OverflowError, OSError):
                pass
        headers["content-type"] = row.content_type
        return Response(body=bytes(row.payload), headers=headers)
    # maindl embeds a current Wii-epoch timestamp, so a persisted artifact
    # and the timestamp of an event row are not valid cache substitutes.
    row = db.execute(
        text("""
        SELECT a.course_id,a.event_id,a.active_from,a.active_until,l.details,c.rkc_payload,
               tracks.payload AS tracks,ghosts.payload AS ghosts
        FROM dwc.mkw_active a JOIN dwc.mkw_localizations l USING (game_id,competition_id,region,language)
        JOIN dwc.mkw_competitions c USING (game_id,competition_id)
        LEFT JOIN dwc.mkw_downloads tracks ON tracks.game_id=a.game_id AND tracks.file_name=:tracks
        LEFT JOIN dwc.mkw_downloads ghosts ON ghosts.game_id=a.game_id AND ghosts.file_name=:ghosts
        WHERE a.game_id=:game AND a.region=:region AND a.language=:language
    """),
        {
            "game": game,
            "region": match[2],
            "language": match[3],
            "tracks": f"tracks/{match[2]}/{match[3]}",
            "ghosts": f"ghosts/{match[2]}/{match[3]}",
        },
    ).first()
    if not row:
        return Response(status=404)
    try:
        payload = formats.distmap(
            row.course_id,
            row.event_id,
            row.active_from,
            row.active_until,
            match[2],
            match[3],
            row.details,
            bytes(row.rkc_payload),
            bytes(row.tracks or b""),
            bytes(row.ghosts or b""),
        )
    except ValueError:
        return Response(status=404)
    return Response(body=payload, headers={"content-type": "application/octet-stream"})


def _integer(value: int, low: int = 0, high: int = 0xFFFFFFFF) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError
    return value


def _string(value: str, limit: int, *, allow_empty: bool = False) -> str:
    if (
        not isinstance(value, str)
        or len(value.encode()) > limit
        or (not allow_empty and not value.strip())
        or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", value)
    ):
        raise ValueError
    return value


def _locale(data: dict) -> dict:
    if not all(
        re.fullmatch(r"[A-Za-z0-9_-]{1,16}", data[key])
        for key in ("region", "language")
    ):
        raise ValueError
    return {
        "game": data["game_id"],
        "region": data["region"],
        "language": data["language"],
    }


def _artifact(db: Session, request: Request, resource: str, data: dict) -> None:
    content_type = "application/octet-stream"
    payload = b""
    if resource == "download-artifacts":
        name = data["file_name"]
        if not DOWNLOAD.fullmatch(name):
            raise ValueError
        if request.method == "POST":
            payload = base64.b64decode(data["payload_base64"].strip(), validate=True)
            if not 0 < len(payload) <= 8 * 1024**2:
                raise ValueError
            if name.startswith("messagedl"):
                content_type = message_type(payload)
                if (
                    data.get("content_type", content_type).lower()
                    != content_type.lower()
                ):
                    raise ValueError
            else:
                content_type = data.get("content_type", content_type)
                if not re.fullmatch(r"[ -~]{1,128}", content_type):
                    raise ValueError
    else:
        locale = _locale(data)
        suffix = f"/{locale['region']}/{locale['language']}"
        if resource == "track-rankings":
            name = "tracks" + suffix
            payload = base64.b64decode(data["payload_base64"].strip(), validate=True)
            if payload:
                formats.validate_tracks(payload)
        else:
            name = "ghosts" + suffix
            raw = data["entries_base64"]
            if not isinstance(raw, list) or len(raw) > 10:
                raise ValueError
            if raw:
                entries = [
                    base64.b64decode(item.strip(), validate=True) for item in raw
                ]
                if any(len(entry) != 132 for entry in entries):
                    raise ValueError
                payload = (
                    len(entries).to_bytes(4, "big")
                    + b"".join(e[:4] for e in entries)
                    + b"".join(e[4:] for e in entries)
                )
    params = {
        "game": data["game_id"],
        "name": name,
        "payload": payload,
        "type": content_type,
    }
    if not payload:
        db.execute(
            text(
                "DELETE FROM dwc.mkw_downloads WHERE game_id=:game AND file_name=:name"
            ),
            params,
        )
    else:
        db.execute(
            text("""
            INSERT INTO dwc.mkw_downloads(game_id,file_name,payload,content_type)
            VALUES (:game,:name,:payload,:type) ON CONFLICT (game_id,file_name)
            DO UPDATE SET payload=excluded.payload,content_type=excluded.content_type,updated_at=now()
        """),
            params,
        )


def _activate(db: Session, data: dict, rotate: bool) -> Response:
    params = _locale(data)
    start = _integer(data.get("active_from", int(time.time())), 0, 253402300798)
    end = data.get("active_until")
    if rotate and data.get("duration_seconds") is not None:
        if end is not None:
            raise ValueError
        end = start + _integer(data["duration_seconds"], 1)
    if end is not None:
        end = _integer(end, start + 1, 253402300799)
    course = _integer(data["race_service_course_id"], 32, 65535)
    event = _integer(data["event_id"], 1, 0x7FFFFFC0)
    # Serialize rotations even if there is no previously active row.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:locale,0))"),
        {"locale": f"mkw/{params['game']}/{params['region']}/{params['language']}"},
    )
    if rotate:
        anchor = data.get("after_competition_id")
        if anchor is None:
            anchor = (
                db.scalar(
                    text("""
                SELECT competition_id FROM dwc.mkw_active WHERE game_id=:game AND region=:region AND language=:language
            """),
                    params,
                )
                or 0
            )
        else:
            anchor = _integer(anchor, 1, 49)
        competition = db.scalar(
            text("""
            SELECT competition_id FROM dwc.mkw_localizations
            WHERE game_id=:game AND region=:region AND language=:language
            ORDER BY (competition_id<=:anchor),competition_id LIMIT 1
        """),
            {**params, "anchor": anchor},
        )
        if not competition:
            raise ValueError
    else:
        competition = _integer(data["competition_id"], 1, 49)
    params.update(id=competition, start=start, end=end, course=course, event=event)
    row = db.execute(
        text("""
        SELECT l.details,c.rkc_payload,c.rkc_source,c.max_time_ms FROM dwc.mkw_localizations l
        JOIN dwc.mkw_competitions c USING (game_id,competition_id)
        WHERE game_id=:game AND competition_id=:id AND region=:region AND language=:language
        FOR SHARE OF l,c
    """),
        params,
    ).first()
    if not row:
        raise ValueError
    db.execute(
        text("""
        INSERT INTO dwc.mkw_active(game_id,competition_id,region,language,course_id,event_id,active_from,active_until)
        VALUES (:game,:id,:region,:language,:course,:event,:start,:end)
        ON CONFLICT (game_id,region,language) DO UPDATE SET competition_id=excluded.competition_id,
            course_id=excluded.course_id,event_id=excluded.event_id,active_from=excluded.active_from,
            active_until=excluded.active_until
    """),
        params,
    )
    if not rotate:
        return Response(status=204)
    current = {"game_id": params["game"], "competition_id": competition}
    locale = {**current, "region": params["region"], "language": params["language"]}
    catalog = {
        "active": {
            **locale,
            "event_id": event,
            "race_service_course_id": course,
            "active_from": start,
            "active_until": end,
        },
        "competition": {
            **current,
            "rkc_payload": list(bytes(row.rkc_payload)),
            "rkc_source": row.rkc_source,
            "max_record_upload_time_ms": row.max_time_ms or None,
        },
        "localization": {**locale, **row.details},
    }
    return Response(
        body=json.dumps(catalog).encode(), headers={"content-type": "application/json"}
    )


def _operator(db: Session, request: Request) -> Response:
    resource = request.path.removeprefix(ADMIN)
    if request.method != "POST" and not (
        request.method == "DELETE" and resource == "download-artifacts"
    ):
        return Response(status=405)
    data = json.loads(request.body)
    if not isinstance(data, dict):
        raise TypeError
    if resource == "wc24-mail":
        return Response(
            body=json.dumps(build_mail(data)).encode(),
            headers={"content-type": "application/json"},
        )
    game = _integer(data["game_id"], 1)
    if resource == "regions":
        region = _integer(data["region_id"])
        name = _string(data["region_name"], 256)
        db.execute(
            text("""
            INSERT INTO dwc.mkw_regions(game_id,region_id,region_name) VALUES (:game,:region,:name)
            ON CONFLICT (game_id,region_id) DO UPDATE SET region_name=excluded.region_name
        """),
            {"game": game, "region": region, "name": name},
        )
    elif resource == "contests":
        ghosts = []
        for ghost in data["ghosts"]:
            raw = bytes.fromhex(ghost["raw_data_hex"])
            if not 0 < len(raw) <= 16000 or len(ghosts) >= 256:
                raise ValueError
            ghosts.append(
                {
                    "profile_id": _integer(ghost["profile_id"], 1),
                    "course_id": _integer(ghost["course_id"]),
                    "level": _integer(ghost["level"]),
                    "raw_data_hex": raw.hex(),
                }
            )
        db.execute(
            text("""
            INSERT INTO dwc.mkw_contests(game_id,region_id,course_id,contest_message,special_message,ghosts)
            VALUES (:game,:region,:course,:contest,:special,CAST(:ghosts AS jsonb))
            ON CONFLICT (game_id,region_id,course_id) DO UPDATE SET contest_message=excluded.contest_message,
                special_message=excluded.special_message,ghosts=excluded.ghosts
        """),
            {
                "game": game,
                "region": _integer(data["region_id"]),
                "course": _integer(data["course_id"]),
                "contest": _string(data["contest_message"], 1024, allow_empty=True),
                "special": _string(data["special_message"], 1024, allow_empty=True),
                "ghosts": json.dumps(ghosts),
            },
        )
    elif resource == "competitions":
        payload = base64.b64decode(data["rkc_payload_base64"].strip(), validate=True)
        limit = formats.competition_limit(payload)
        db.execute(
            text("""
            INSERT INTO dwc.mkw_competitions(game_id,competition_id,rkc_payload,rkc_source,max_time_ms)
            VALUES (:game,:id,:payload,:source,:limit) ON CONFLICT (game_id,competition_id)
            DO UPDATE SET rkc_payload=excluded.rkc_payload,rkc_source=excluded.rkc_source,max_time_ms=excluded.max_time_ms
        """),
            {
                "game": game,
                "id": _integer(data["competition_id"], 1, 49),
                "payload": payload,
                "source": _string(data["rkc_source"], 512),
                "limit": limit,
            },
        )
    elif resource == "competition-localizations":
        details = {
            "title": _string(data["title"], 8192),
            "wii_description": _string(data["wii_description"], 8192),
            "text_source": _string(data["text_source"], 512),
        }
        for field in ("body_title", "history_title", "letter_text", "html_description"):
            if data.get(field) is not None:
                details[field] = _string(data[field], 8192, allow_empty=True)
        if re.search(r"[\r\n]", details.get("history_title", "")):
            raise ValueError
        params = {
            **_locale(data),
            "id": _integer(data["competition_id"], 1, 49),
            "details": json.dumps(details),
        }
        if not db.scalar(
            text("""
            INSERT INTO dwc.mkw_localizations(game_id,competition_id,region,language,details)
            SELECT game_id,competition_id,:region,:language,CAST(:details AS jsonb)
            FROM dwc.mkw_competitions WHERE game_id=:game AND competition_id=:id
            ON CONFLICT (game_id,competition_id,region,language) DO UPDATE SET details=excluded.details
            RETURNING competition_id
        """),
            params,
        ):
            raise ValueError
    elif resource in ("active-competition", "active-competition/rotate"):
        return _activate(db, data, resource.endswith("/rotate"))
    elif resource in ("download-artifacts", "track-rankings", "special-ghosts"):
        _artifact(db, request, resource, data)
    else:
        return Response(status=404)
    return Response(status=204)


def handle(db: Session, request: Request) -> Response:
    if request.path.startswith(ADMIN):
        if not authorized(request, TOKEN):
            return Response(status=401 if os.getenv(TOKEN) else 404)
        if len(request.body) > 12 * 1024**2:
            return Response(status=413)
        try:
            return _operator(db, request)
        except (
            KeyError,
            TypeError,
            AttributeError,
            ValueError,
            RecursionError,
            OverflowError,
        ):
            return Response(status=400)
    if request.path.startswith("/raceservice/"):
        return (
            _download(db, request)
            if request.method in ("GET", "HEAD")
            else Response(status=405)
        )
    if request.path not in (SOAP_PATH, "/RaceService/test.txt"):
        return Response(status=404)
    if request.method in ("GET", "HEAD"):
        return Response(
            body=b"GameSpy Race endpoint",
            headers={"content-type": "text/plain; charset=utf-8"},
        )
    if request.method != "POST" or request.path != SOAP_PATH:
        return Response(status=405)
    if len(request.body) > 2 * 1024**2:
        return Response(status=413)
    return soap(db, request)
