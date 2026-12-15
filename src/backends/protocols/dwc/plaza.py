"""Generation IV Plaza lobby, profile exchange and operator-managed live events."""

import os
import string
import struct
from typing import Annotated

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.dwc.admin import authorized
from backends.protocols.dwc.pokemon import plain, resolve
from core.contracts.dwc.http import Request, Response

_BASE = "/pokemondpds/web/enc/lobby/"
_STATE_PATH = "/internal/pkmn-plaza/runtime-state"
_GET = {
    "getSchedule.asp": "schedule",
    "getVIP.asp": "vip",
    "getQuestionnaire.asp": "questionnaire",
}
_EVENTS = (
    "Lock",
    "NeonA0",
    "NeonA1",
    "NeonA2",
    "NeonA3",
    "NeonA4",
    "NeonA5",
    "NeonB0",
    "NeonB1",
    "NeonB2",
    "NeonB3",
    "NeonC0",
    "NeonC1",
    "NeonC2",
    "NeonC3",
    "MinigameEnd",
    "FireWorksStart",
    "FireWorksEnd",
    "Parade",
    "Close",
)
_CHARACTERS: dict[str, int] = dict(
    zip(
        " !?,./'\":;-&",
        (
            0x1DE,
            0x1AB,
            0x1AC,
            0x1AD,
            0x1AE,
            0x1B1,
            0x1B3,
            0x1B5,
            0x1C4,
            0x1C5,
            0x1BE,
            0x1C2,
        ),
        strict=True,
    )
)
_CHARACTERS.update(
    {
        c: n
        for n, c in enumerate(
            string.digits + string.ascii_uppercase + string.ascii_lowercase, 0x121
        )
    }
)


def _encode(value: str, width: int) -> bytes:
    if len(value) >= width // 2:
        raise ValueError
    encoded = b"".join(struct.pack("<H", _CHARACTERS[ch]) for ch in value)
    return (encoded + b"\xff\xff").ljust(width, b"\0")


class Event(BaseModel):
    time: int
    event: str


class Schedule(BaseModel):
    lock_time: int
    random: int
    room_flag: int
    room_type: int
    season: int
    schedule_records: Annotated[list[Event], Field(max_length=65535)]

    def encode(self) -> bytes:
        header = struct.pack(
            "<IIIBBH",
            self.lock_time,
            self.random,
            self.room_flag,
            self.room_type,
            self.season,
            len(self.schedule_records),
        )
        return header + b"".join(
            struct.pack("<ii", e.time, _EVENTS.index(e.event))
            for e in self.schedule_records
        )


class VIP(BaseModel):
    profile_id: int
    key: int


class Question(BaseModel):
    question_serial_no: int
    question_no: int
    question_sentence: str
    answers: tuple[str, str, str]
    multi_language_summarize_flags: Annotated[
        list[int], Field(min_length=12, max_length=12)
    ]
    is_special_week: bool

    def encode(self) -> bytes:
        return (
            struct.pack("<ii", self.question_serial_no, self.question_no)
            + _encode(self.question_sentence, 220)
            + b"".join(_encode(answer, 36) for answer in self.answers)
            + bytes(self.multi_language_summarize_flags)
            + struct.pack("<I", self.is_special_week)
        )


class Questionnaire(BaseModel):
    current_questionnaire_record: Question
    last_questionnaire_record: Question
    last_result: tuple[int, int, int]
    last_multi_result: tuple[int, int, int]

    def encode(self) -> bytes:
        return (
            self.current_questionnaire_record.encode()
            + self.last_questionnaire_record.encode()
            + struct.pack("<6i", *self.last_result, *self.last_multi_result)
        )


class Update(BaseModel):
    schedule: Schedule | None = None
    vip_records: list[VIP] | None = None
    questionnaire: Questionnaire | None = None


def _update(db: Session, request: Request) -> Response:
    token = "UNISPY_PKMN_PLAZA_INTERNAL_TOKEN"
    if not os.getenv(token, "").strip():
        return Response(status=404)
    if not authorized(request, token):
        return Response(status=401)
    if request.method != "POST":
        return Response(status=405)
    try:
        update = Update.model_validate_json(request.body, strict=True)
        fields = {
            "schedule": update.schedule.encode() if update.schedule else None,
            "vip": b"".join(
                struct.pack("<ii", v.profile_id, v.key) for v in update.vip_records
            )
            if update.vip_records is not None
            else None,
            "questionnaire": update.questionnaire.encode()
            if update.questionnaire
            else None,
        }
    except (ValueError, KeyError, struct.error, OverflowError):
        return Response(status=400)
    if all(value is None for value in fields.values()):
        return Response(status=400)
    if None in fields.values():
        # Patches can only apply to a fully provisioned state. COALESCE retains
        # values from the latest committed revision during concurrent updates.
        updated = db.scalar(
            text("""
            UPDATE dwc.pkmn_plaza_runtime
            SET schedule=coalesce(:schedule,schedule), vip=coalesce(:vip,vip),
                questionnaire=coalesce(:questionnaire,questionnaire)
            WHERE singleton RETURNING singleton
        """),
            fields,
        )
        return Response(status=204 if updated else 409)
    db.execute(
        text("""
        INSERT INTO dwc.pkmn_plaza_runtime (schedule,vip,questionnaire)
        VALUES (:schedule,:vip,:questionnaire)
        ON CONFLICT (singleton) DO UPDATE SET
        schedule=excluded.schedule,vip=excluded.vip,questionnaire=excluded.questionnaire
    """),
        fields,
    )
    return Response(status=204)


def _binary(body: bytes) -> Response:
    return Response(body=body, headers={"Content-Type": "application/octet-stream"})


def handle(db: Session, request: Request) -> Response:
    if request.path == _STATE_PATH:
        return _update(db, request)
    route = request.path.removeprefix(_BASE)
    if not request.path.startswith(_BASE) or (
        route not in _GET
        and route not in ("checkProfile.asp", "submitQuestionnaire.asp")
    ):
        return plain("unknown pokemon plaza route", 404)
    if request.method not in ("GET", "POST"):
        return Response(status=405)
    try:
        ttl = int(os.getenv("UNISPY_PKMN_PLAZA_WRAPPER_TOKEN_TTL_SECS", "300"))
    except ValueError:
        return Response(status=503)
    result = resolve(db, request, os.getenv("UNISPY_PKMN_PLAZA_KEY", ""), ttl)
    if isinstance(result, Response):
        return result
    pid, body = result
    if route == "checkProfile.asp":
        if len(body) != 168:
            return plain("invalid plaza profile request", 400)
        db.execute(
            text("""
            INSERT INTO dwc.pkmn_plaza_profiles (pid,data) VALUES (:pid,:data)
            ON CONFLICT (pid) DO UPDATE SET data=excluded.data
        """),
            {"pid": pid, "data": body[4:]},
        )
        return _binary(body[16:])
    if route == "submitQuestionnaire.asp":
        if len(body) != 44:
            return plain("invalid plaza questionnaire submission", 400)
        values = struct.unpack("<i16siiiIiHH", body)
        if values[0] != pid:
            return plain(
                "questionnaire profile ID does not match authenticated PID", 400
            )
        columns = (
            "pid",
            "context",
            "serial",
            "question",
            "answer",
            "ot",
            "gender",
            "country",
            "region",
        )
        db.execute(
            text("""
            INSERT INTO dwc.pkmn_plaza_submissions (pid,request_context,serial,question,answer,ot,gender,country,region)
            VALUES (:pid,:context,:serial,:question,:answer,:ot,:gender,:country,:region)
        """),
            dict(zip(columns, values, strict=True)),
        )
        return _binary(b"\0\0\0\0thx\0")
    state = (
        db.execute(
            text(
                "SELECT schedule,vip,questionnaire FROM dwc.pkmn_plaza_runtime WHERE singleton"
            )
        )
        .mappings()
        .first()
    )
    if state is None:
        return plain("pkmn-plaza runtime state is not provisioned", 503)
    return _binary(bytes(4) + bytes(state[_GET[route]]))
