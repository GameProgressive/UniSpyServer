import struct

from core.contracts.dwc.rankings import UINT32_MAX, Mode, Ranking, TitleKey


def rankings(
    key: TitleKey, mode: Mode, rows: list[Ranking], total: int, now: int
) -> bytes:
    message = bytearray(struct.pack("<III", mode, len(rows), min(total, UINT32_MAX)))
    for row in rows:
        padded = row.data + bytes(-len(row.data) % 4)
        age = min(max(0, now - row.updated_at) // 60, UINT32_MAX)
        message.extend(
            struct.pack(
                "<IIiIII",
                min(row.order, UINT32_MAX),
                row.pid,
                row.score,
                row.region,
                age,
                len(padded),
            )
        )
        message.extend(padded)
    return key.sign(bytes(message))
