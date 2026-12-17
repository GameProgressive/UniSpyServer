from core.settings import runtime_options

from core.contracts.nintendo_wifi_connection.pokemon import Record


def valid_record(record: Record | None) -> bool:
    if record is None:
        return False
    species, item, moves = record.species, record.item, record.moves
    return (
        1 <= species <= 649
        and (species not in (25, 641, 642, 645, 646, 647) or record.form == 0)
        and not (
            113 <= item <= 115
            or 120 <= item <= 133
            or 328 <= item <= 503
            or 505 <= item <= 536
            or item in (574, 576, 578, 579)
            or item >= 592
        )
        and 1 <= record.ability <= 164
        and record.effort <= 510
        and all(move != 165 and move <= 559 for move in moves)
    )


def _tail() -> bytes:
    tails = set()
    for name in (
        "UNISPY_PKMN_VLDT_RESPONSE_TAIL_HEX",
        "UNISPY_PKMN_VLDT_SIGNATURE_HEX",
    ):
        if name in runtime_options:
            value = runtime_options[name].strip()
            tail = bytes.fromhex(value) if value else bytes(128)
            if len(tail) != 128 or (value and len(value) != 256):
                raise ValueError("Invalid response tail")
            tails.add(tail)
    if len(tails) > 1:
        raise ValueError("Conflicting response tails")
    return next(iter(tails), bytes(128))
