import binascii
import struct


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
