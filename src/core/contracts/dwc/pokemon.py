import hashlib

from core.contracts.gateway import Message


def sign_token(key: str, token: str) -> str:
    return hashlib.sha1((key + token).encode()).hexdigest()


class Query(Message):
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
    op: int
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
    ranking: int = 0
    species: int = 0
    month: int = 0
    trainer: int = 0
    entries: list[tuple[int, int]] = []
