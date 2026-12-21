from typing import Literal

from pydantic import Field

from core.contracts.gateway import Message


class Query(Message):
    generation: int = 0
    family: str = ""
    action: str = ""
    invalid_shape: bool = False
    configured: bool = False
    redeem_lease: bool = False
    lease_id: str = ""
    size: int = 0
    search: tuple[int, int, int, int, int] | None = None
    exchanged: bool = False
    criteria: tuple[int, int, int, int, int, int, int] | None = None
    country: int = 0
    target: int = 0
    rank: int = 0
    room: int = 0
    wins: int = 0
    leader: bytes | None = None
    questionnaire: tuple[int, bytes, int, int, int, int, int, int, int] | None = None
    echo: bytes = b""
    special_profile: bool = False
    pid: int = 0
    proof: str | None = None
    payload: bytes | None = None
    error: str = ""


class Record(Message):
    species: int
    item: int
    moves: list[int]
    ability: int
    form: int
    effort: int


class Terminal(Message):
    sequence: int | None = None
    generation: Literal[4, 5]
    action: Literal["publish", "browse", "rankings", "upload", "search", "save", "view"]
    gallery: Literal["musical", "dressup", "box"] = "box"
    formats: list[int] = Field(default_factory=list, max_length=256)
    popular: bool = False
    ranked: bool = False
    pid: int
    category: int = 0
    serial: int = 0
    content: bytes = b""
    signature: bytes = b""
    header: bytes = b""
    party: list[int] = []
    metagame: int = 0
    country: int = 0
    region: int = 0
    species: int = 0
    month: int = 0
    trainer: int = 0
    entries: list[tuple[int, int]] = []
