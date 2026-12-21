"""RaceService routes and bearer-protected score and event provisioning."""

import json
import re
import time

from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.mario_kart_wii_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.nintendo_wifi_connection.admin import authorized
from core.contracts.nintendo_wifi_connection.http import Request
from core.contracts.nintendo_wifi_connection.mario_kart_wii_results import (
    MKWRaceResult,
)
from core.settings import runtime_options

from . import data as storage
from .requests import MKWRaceRequest
from .responses import MKWRaceResponse
from .soap import soap

SOAP_PATH = "/RaceService/NintendoRacingService.asmx"
ADMIN = "/internal/mkw-race/"
TOKEN = "UNISPY_MKW_RACE_INTERNAL_TOKEN"
DOWNLOAD = re.compile(
    r"(maindl|messagedl)_([A-Za-z0-9-]{1,16})_([A-Za-z0-9-]{1,16})\.ashx"
)


def _download(db: Session, request: fnt.MKWRaceRequest) -> MKWRaceResult:
    if request.download is None:
        return MKWRaceResult(status=404)
    name, kind, region, language = request.download
    game = int(runtime_options.get("UNISPY_MKW_RACE_DOWNLOAD_GAME_ID", "1687"))
    if kind == "messagedl":
        row = storage.select_mkw_downloads(db, {"game": game, "name": name}).first()
        if not row:
            return MKWRaceResult(status=404)
        return MKWRaceResult(
            body=bytes(row.payload),
            modified=int(row.updated_at.timestamp()),
            media_type=row.content_type,
        )
    # maindl embeds a current Wii-epoch timestamp, so a persisted artifact
    # and the timestamp of an event row are not valid cache substitutes.
    row = storage.select_mkw_active(
        db,
        {
            "game": game,
            "region": region,
            "language": language,
            "tracks": f"tracks/{region}/{language}",
            "ghosts": f"ghosts/{region}/{language}",
        },
    ).first()
    if not row:
        return MKWRaceResult(status=404)
    return MKWRaceResult(
        distribution=(
            row.course_id,
            row.event_id,
            row.active_from,
            row.active_until,
            region,
            language,
            row.details,
            bytes(row.rkc_payload),
            bytes(row.tracks or b""),
            bytes(row.ghosts or b""),
        ),
    )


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
            payload = request.asset
            if payload is None:
                raise ValueError
            if not 0 < len(payload) <= 8 * 1024**2:
                raise ValueError
            content_type = data.get("content_type", content_type)
            if not re.fullmatch(r"[ -~]{1,128}", content_type):
                raise ValueError
    else:
        locale = _locale(data)
        suffix = f"/{locale['region']}/{locale['language']}"
        if resource == "track-rankings":
            name = "tracks" + suffix
            payload = request.asset
            if payload is None:
                raise ValueError
            if len(payload) > 0x39C0:
                raise ValueError
        else:
            name = "ghosts" + suffix
            payload = request.asset
            if payload is None:
                raise ValueError
            if len(payload) > 1324:
                raise ValueError
    params = {
        "game": data["game_id"],
        "name": name,
        "payload": payload,
        "type": content_type,
    }
    if not payload:
        storage.delete_mkw_downloads(db, params)
    else:
        storage.insert_mkw_downloads(db, params)


def _activate(db: Session, data: dict, rotate: bool) -> MKWRaceResult:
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
    storage.select_activate(
        db, {"locale": f"mkw/{params['game']}/{params['region']}/{params['language']}"}
    )
    if rotate:
        anchor = data.get("after_competition_id")
        if anchor is None:
            anchor = storage.select_mkw_active_activate(db, params) or 0
        else:
            anchor = _integer(anchor, 1, 49)
        competition = storage.select_mkw_localizations(db, {**params, "anchor": anchor})
        if not competition:
            raise ValueError
    else:
        competition = _integer(data["competition_id"], 1, 49)
    params.update(id=competition, start=start, end=end, course=course, event=event)
    row = storage.select_mkw_localizations_activate(db, params).first()
    if not row:
        raise ValueError
    storage.insert_mkw_active(db, params)
    if not rotate:
        return MKWRaceResult(status=204)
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
    return MKWRaceResult(
        body=json.dumps(catalog).encode(), headers={"content-type": "application/json"}
    )


def _operator(db: Session, request: Request) -> MKWRaceResult:
    resource = request.path.removeprefix(ADMIN)
    if request.method != "POST" and not (
        request.method == "DELETE" and resource == "download-artifacts"
    ):
        return MKWRaceResult(status=405)
    data = json.loads(request.body)
    if not isinstance(data, dict):
        raise TypeError
    if resource == "wc24-mail":
        return MKWRaceResult(
            body=b"",
            headers={"content-type": "application/json"},
        )
    game = _integer(data["game_id"], 1)
    if resource == "regions":
        region = _integer(data["region_id"])
        name = _string(data["region_name"], 256)
        storage.insert_mkw_regions(db, {"game": game, "region": region, "name": name})
    elif resource == "contests":
        ghosts = []
        for ghost in data["ghosts"]:
            raw = ghost["raw_data_hex"]
            if (
                not isinstance(raw, str)
                or not 0 < len(raw) <= 32000
                or len(ghosts) >= 256
            ):
                raise ValueError
            ghosts.append(
                {
                    "profile_id": _integer(ghost["profile_id"], 1),
                    "course_id": _integer(ghost["course_id"]),
                    "level": _integer(ghost["level"]),
                    "raw_data_hex": raw,
                }
            )
        storage.insert_mkw_contests(
            db,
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
        payload = request.asset
        if payload is None:
            raise ValueError
        limit = _integer(data["competition_limit"], 0)
        storage.insert_mkw_competitions(
            db,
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
        if not storage.insert_mkw_localizations(db, params):
            raise ValueError
    elif resource in ("active-competition", "active-competition/rotate"):
        return _activate(db, data, resource.endswith("/rotate"))
    elif resource in ("download-artifacts", "track-rankings", "special-ghosts"):
        _artifact(db, request, resource, data)
    else:
        return MKWRaceResult(status=404)
    return MKWRaceResult(status=204)


class MKWRaceHandler(HandlerBase[MKWRaceRequest]):
    _request: MKWRaceRequest
    _result: MKWRaceResult
    response: MKWRaceResponse

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = MKWRaceResult(status=self._error)
            return
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.MKWRaceRequest) -> MKWRaceResult:
        if request.path.startswith(ADMIN):
            if not authorized(request, TOKEN):
                return MKWRaceResult(status=401 if runtime_options.get(TOKEN) else 404)
            if request.invalid_publication:
                return MKWRaceResult(status=400)
            if len(request.body) > 12 * 1024**2:
                return MKWRaceResult(status=413)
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
                return MKWRaceResult(status=400)
        if request.download is not None:
            return _download(db, request)
        if request.path != SOAP_PATH:
            return MKWRaceResult(status=404)
        if request.method != "POST" or request.path != SOAP_PATH:
            return MKWRaceResult(status=405)
        if len(request.body) > 2 * 1024**2:
            return MKWRaceResult(status=413)
        return soap(db, request)
