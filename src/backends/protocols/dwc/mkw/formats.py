"""Big-endian Wii RFL, RKC and Distmap formats for RaceService."""

import binascii
import struct
import time
from datetime import UTC, datetime


def validate_mii(data: bytes) -> None:
    if len(data) != 76 or binascii.crc_hqx(data[:74], 0) != int.from_bytes(
        data[74:], "big"
    ):
        raise ValueError("Invalid stored Mii checksum")
    header, name = struct.unpack_from(">HH", data)
    month, day = (header >> 10) & 15, (header >> 5) & 31
    if (
        not name
        or max(data[22:24]) > 128
        or (header >> 1) & 15 > 11
        or month > 12
        or bool(day) != bool(month)
        or day > (0, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month]
    ):
        raise ValueError("Invalid Mii profile")
    mii, console = struct.unpack_from(">II", data, 24)
    face, hair, brow, brow_pos, eye, eye_pos, nose, mouth, glasses, beard, mole = (
        struct.unpack_from(">11H", data, 32)
    )
    if mii & 0x20000000 or ((mii or console) and not mii & 0x80000000 and not face & 4):
        raise ValueError("Invalid create ID")
    if (
        (face >> 10) & 7 > 5
        or (face >> 6) & 15 > 11
        or hair >> 9 > 71
        or brow >> 11 > 23
        or (brow >> 6) & 31 > 11
        or (brow_pos >> 9) & 15 > 8
        or brow_pos & 15 > 12
        or not 3 <= (brow_pos >> 4) & 31 <= 18
        or eye >> 10 > 47
        or (eye >> 5) & 31 > 7
        or eye & 31 > 18
        or eye_pos >> 13 > 5
        or (eye_pos >> 9) & 15 > 7
        or (eye_pos >> 5) & 15 > 12
        or nose >> 12 > 11
        or (nose >> 8) & 15 > 8
        or (nose >> 3) & 31 > 18
        or mouth >> 11 > 23
        or (mouth >> 9) & 3 > 2
        or (mouth >> 5) & 15 > 8
        or mouth & 31 > 18
        or glasses >> 12 > 8
        or (glasses >> 9) & 7 > 5
        or (glasses >> 5) & 15 > 7
        or glasses & 31 > 20
        or (beard >> 5) & 15 > 8
        or beard & 31 > 16
        or (mole >> 11) & 15 > 8
        or (mole >> 1) & 31 > 16
        or (mole >> 6) & 31 > 30
    ):
        raise ValueError("Invalid stored Mii appearance")


def validate_tracks(data: bytes) -> None:
    if len(data) != 0x39C0:
        raise ValueError
    for offset in range(0, len(data), 0xE0):
        multiplier, limit, best = struct.unpack_from(">III", data, offset)
        if not limit or not best or (offset < 64 * 0xE0 and multiplier > 100):
            raise ValueError
        validate_mii(data[offset + 12 : offset + 88])


def _yaz0(data: bytes) -> bytes:
    if len(data) < 16 or data[:4] != b"Yaz0":
        raise ValueError
    size = int.from_bytes(data[4:8], "big")
    if not 32 <= size <= 2 * 1024**2:
        raise ValueError
    output = bytearray()
    i = 16
    while len(output) < size:
        flags = data[i]
        i += 1
        for bit in range(7, -1, -1):
            if len(output) >= size:
                break
            if flags & (1 << bit):
                output.append(data[i])
                i += 1
            else:
                pair = (data[i] << 8) | data[i + 1]
                i += 2
                distance = (pair & 0xFFF) + 1
                count = (pair >> 12) + 2
                if count == 2:
                    count = data[i] + 18
                    i += 1
                if distance > len(output) or len(output) + count > size:
                    raise ValueError
                for _ in range(count):
                    output.append(output[-distance])
    if any(data[i:]):
        raise ValueError
    return bytes(output)


def _u8(data: bytes) -> dict[tuple[int, bytes], tuple[int, int, int]]:
    magic, root, header_len, start = struct.unpack_from(">4I", data)
    end = root + header_len
    if magic != 0x55AA382D or not 32 <= root < end <= start <= len(data):
        raise ValueError
    flag, parent, count = struct.unpack_from(">3I", data, root)
    strings = root + 12 * count
    if (
        flag != 0x01000000
        or parent
        or not 4 <= count <= 4096
        or strings >= end
        or data[strings]
    ):
        raise ValueError
    directories = [(0, count)]
    entries: dict[tuple[int, bytes], tuple[int, int, int]] = {}
    for i in range(1, count):
        while directories[-1][1] <= i:
            directories.pop()
        parent, upper = directories[-1]
        flag, offset, length = struct.unpack_from(">3I", data, root + 12 * i)
        pos = strings + (flag & 0xFFFFFF)
        name = data[pos : data.index(b"\0", pos, min(end, pos + 256))]
        if not name or name == b".." or b"/" in name or (parent, name) in entries:
            raise ValueError
        if flag >> 24 == 1:
            if offset != parent or not i < length <= upper:
                raise ValueError
            directories.append((i, length))
            entries[parent, name] = (i, 0, 0)
        elif flag >> 24 == 0 and start <= offset <= offset + length <= len(data):
            entries[parent, name] = (0, offset, length)
        else:
            raise ValueError
    return entries


def validate_board(data: bytes) -> None:
    if not 64 <= len(data) <= 1024**2:
        raise ValueError
    entries = _u8(data)
    for name in (b"thumbnail_LZ.bin", b"letter_LZ.bin", b"chjump.bin"):
        kind, offset, length = entries[0, name]
        if kind or length < 4:
            raise ValueError
        if name == b"chjump.bin":
            block = data[offset : offset + length]
            if (
                length < 32
                or block[:4] != b"ChJp"
                or int.from_bytes(block[4:8], "big") != length
            ):
                raise ValueError
            start, size = struct.unpack_from(">II", block, 24)
            if start < 32 or start + size > length:
                raise ValueError
        elif (
            data[offset] != 16
            or not 32
            <= int.from_bytes(data[offset + 1 : offset + 4], "little")
            <= 2 * 1024**2
        ):
            raise ValueError


def _course_archive(data: bytes, mode: int) -> None:
    entries = _u8(data)
    top = entries.get((0, b"."), (0, 0, 0))[0]
    kind, offset, length = entries[top, b"course.kmp"]
    items = entries[top, b"ItemSlotTable"][0]
    if kind or not items or not entries[top, b"AIParam"][0]:
        raise ValueError
    kmp = data[offset : offset + length]
    _validate_kmp(kmp)
    if table := entries.get((items, b"ItemSlotTable.slt")):
        _, offset, length = table
        buf = data[offset : offset + length]
        pos = 1
        for matrix in range(6):
            distributions, items_count = struct.unpack_from(">BB", buf, pos)
            pos += 2 + distributions * items_count
            copied = matrix in ((2, 3, 5) if mode == 1 else (0, 1, 5))
            if pos > length or (copied and distributions and items_count > 19):
                raise ValueError


def competition_limit(rkc: bytes) -> int:
    if (
        not 80 < len(rkc) <= 0x5000
        or rkc[:4] != b"RKCT"
        or rkc[16:20] != b"RKCO"
        or rkc[76:80] != b"RKCS"
    ):
        raise ValueError
    mode, course, engine = struct.unpack_from(">HBB", rkc, 20)
    if (
        struct.unpack_from(">II", rkc, 4) != (len(rkc), 80)
        or mode not in (0, 1, 3, 4, 5, 6, 7, 11, 12)
        or not (course <= 41 or 54 <= course <= 58)
        or engine > 2
        or int.from_bytes(rkc[26:28], "big") > 2
        or rkc[62] > 1
        or rkc[68] > 3
        or int.from_bytes(rkc[64:66], "big").bit_count() > 2
    ):
        raise ValueError
    try:
        _course_archive(_yaz0(rkc[80:]), mode)
    except (IndexError, KeyError, struct.error) as ex:
        raise ValueError("Invalid competition archive") from ex
    return (int.from_bytes(rkc[70:72], "big") * 1000 + 30) // 60


def distmap(
    course: int,
    event: int,
    start: int,
    end: int | None,
    region: str,
    language: str,
    details: dict,
    rkc: bytes,
    tracks: bytes,
    ghosts: bytes,
) -> bytes:
    now = int(time.time())
    data = bytearray(0xBC00)
    state = 3 if start > now else 2 if end is not None and end <= now else 1
    struct.pack_into(">HBxQ", data, 0, 3, 2, now - 946684800)
    struct.pack_into(">BHI", data, 0x25, state, course, event)
    for offset in (0x160, 0x174):
        for i, rating in enumerate((3500, 2000, 1250, 2000, 3000)):
            struct.pack_into(">HH", data, offset + 4 * i, rating, rating)
    title = details["title"].encode("utf-16-be")[:128]
    if len(title) > 1 and 0xD8 <= title[-2] <= 0xDB:
        title = title[:-2]
    data[0x260 : 0x260 + len(title)] = title
    highlight = "\x1a\u0800\x011"
    reset = "\x1a\u0800\x01\x00"
    text = str(event)
    if details.get("history_title"):
        text += " " + details["history_title"]
    body = details.get("body_title") or details["title"]
    description = details["wii_description"]
    message = f"{body}{reset}\n\n{description}\n\n".replace("\r\n", "\n").replace(
        "\r", "\n"
    )
    text += "\r\n\r\n\n" + highlight + message
    if end and language.lower() == "en":
        dt = datetime.fromtimestamp(end - 1, UTC)
        deadline = (
            f"This tournament ends {dt.month}/{dt.day}"
            if region.lower() == "us"
            else f"Deadline: {dt.day}/{dt.month}"
        )
        text += highlight + deadline + "\n"
    encoded = text.encode("utf-16-be")
    if len(encoded) > 0x500:
        raise ValueError("Competition message exceeds the fixed field")
    data[0x2E0 : 0x2E0 + len(encoded)] = encoded
    ghost_offset = (0x41C0 + len(rkc) + 31) & ~31
    for i, (offset, payload) in enumerate(
        ((0x800, tracks), (0x41C0, rkc), (ghost_offset, ghosts))
    ):
        if payload:
            struct.pack_into(">II", data, 0x7E0 + 8 * i, offset, len(payload))
            data[offset : offset + len(payload)] = payload
    return bytes(data)


def _validate_kmp(kmp: bytes) -> None:
    if struct.unpack_from(">4sIHHI", kmp) != (b"RKMD", len(kmp), 15, 0x4C, 0x9D8):
        raise ValueError
    offsets = [0x4C + n for n in struct.unpack_from(">15I", kmp, 16)] + [len(kmp)]
    if offsets[0] != 0x4C:
        raise ValueError
    names = b"KTPT ENPT ENPH ITPT ITPH CKPT CKPH GOBJ POTI AREA CAME JGPT CNPT MSPT STGI".split()
    sizes = (28, 20, 16, 20, 16, 20, 16, 60, 0, 48, 72, 28, 28, 28, 12)
    counts = []
    for i, name in enumerate(names):
        start, end = offsets[i], offsets[i + 1]
        if not start + 8 <= end <= len(kmp):
            raise ValueError
        actual, count, extra = struct.unpack_from(">4sHH", kmp, start)
        if actual != name:
            raise ValueError
        counts.append(count)
        cursor = start + 8
        if name == b"POTI":
            points = 0
            for _ in range(count):
                if cursor + 4 > end:
                    raise ValueError
                n = struct.unpack_from(">H", kmp, cursor)[0]
                points += n
                cursor += 4 + 16 * n
            if points != extra:
                raise ValueError
        else:
            cursor += count * sizes[i]
        if cursor != end and (i != 14 or cursor > end or any(kmp[cursor:end])):
            raise ValueError
        if name in (b"ENPH", b"ITPH", b"CKPH"):
            covered = set()
            for pos in range(start + 8, end, 16):
                first, num = kmp[pos : pos + 2]
                if first + num > counts[i - 1] or any(
                    b < 255 and b >= count for b in kmp[pos + 2 : pos + 14]
                ):
                    raise ValueError
                points = range(first, first + num)
                if not covered.isdisjoint(points):
                    raise ValueError
                covered.update(points)
            if len(covered) != counts[i - 1]:
                raise ValueError
