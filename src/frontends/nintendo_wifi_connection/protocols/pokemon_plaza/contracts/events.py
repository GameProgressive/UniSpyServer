import string, struct
from typing import Annotated
from pydantic import BaseModel, Field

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


def prepare(body):
    update = Update.model_validate_json(body, strict=True)
    fields = {
        "schedule": update.schedule.encode() if update.schedule else None,
        "vip": (
            b"".join(
                struct.pack("<ii", v.profile_id, v.key) for v in update.vip_records
            )
            if update.vip_records is not None
            else None
        ),
        "questionnaire": (
            update.questionnaire.encode() if update.questionnaire else None
        ),
    }
    return fields
