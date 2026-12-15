from core.contracts.gateway import Message


class Redirect(Message):
    pass


class Observation(Message):
    multiple: bool


class Ladder(Message):
    names: list[str] = []
    report: bytes | None = None
