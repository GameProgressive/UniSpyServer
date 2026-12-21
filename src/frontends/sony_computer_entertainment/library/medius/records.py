from core.contracts.sony_computer_entertainment.commands import Record


def record(tag: int, payload: bytes) -> Record:
    return Record(tag=tag, payload=payload)
