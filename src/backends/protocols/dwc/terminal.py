"""Pokémon Global Terminal. The generation is selected by the TCP listener."""

import struct
from collections import defaultdict

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.dwc.http import Request, Response

_GEN4_SIZES = {
    0x08: 0x360,
    0x09: 0x14C,
    0x20: 0x220,
    0x21: 0x14C,
    0xD8: 0x1E8C,
    0xD9: 0x15C,
    0xDA: 0x14C,
    0xDB: 0x148,
    0xF0: 0x140,
    0xF1: 0x164,
}
_GEN5_SIZES = {
    0x08: 0x370,
    0x09: 0x14C,
    0xF0: 0x1AE8,
    0xF1: 0x15C,
    0xF2: 0x14C,
    0xF3: 0x148,
}
_ERROR = b"\x02\0"
_OK = bytes(2)
# The fixed permutation used by the Gen IV packet format after the first five bytes.
_PAD = bytes.fromhex(
    "1F98A546765C3D0E931833280B07038202438A86DB383419D6F959B2AD6A7DBC"
    "EEE03A3FCA4C2568F4A95BF722605A6FFA1B79E917B1009CAA5E9DFFEAA00D4B"
    "75F661855DBBDCFB642E7AABF1E8440CB88FA80A8EBDE13BFC3C9F1A56C5E2F5"
    "47D9D78CCD97F07B8BC34F450490811E6BC9D373C6E724BA32F3C0EC57CCC4B6"
    "C1AEAF88F284CE4A0F9441B4742AD1701CD4B0C20908169BB58D2BD289B799A1"
    "306554409671FEBF3106E514E6DA4826AC879AD8A6EB92CFFD771D219E363553"
    "3ED0D562585F637C7E5229122C78059155E3A2B9F8509513807F1127CB374E51"
    "15EFA7724D8349A469DE20A367DF1042396C2DC723E4DDEDBE66B32F016E6DC8"
)
_VIDEO_TEMPLATES = (
    "693612752240",
    "807262491441",
    "149738576472",
    "941763962753",
    "464299734614",
    "951097866355",
    "887444346296",
    "637756761957",
    "267232458978",
    "219179916569",
)


def crypt_gen4(packet: bytes) -> bytes:
    offset = packet[0] + packet[4]
    return packet[:5] + bytes(
        value ^ _PAD[(i + offset) & 255] for i, value in enumerate(packet[5:], 5)
    )


def _video_serial(key: int) -> int:
    # Public video numbers permute the decimal digits of a 12-place sequence.
    digits = list(map(int, f"{key:012d}"))
    template = list(map(int, _VIDEO_TEMPLATES[digits[-1]]))
    shift = (digits[9] + digits[10]) % 10
    if shift + template[1] > 9:
        template[0] -= 1
    template[0] = (template[0] + shift - digits[0]) % 9 or 9
    template[1] = (template[1] + shift) % 10
    for index in range(1, 10):
        template[index + 1] = (template[index + 1] + shift - digits[index]) % 10
    return int("".join(map(str, template)))


def _gallery(db: Session, gen: int, op: int, pid: int, data: bytes) -> bytes:
    kind = "musical" if gen == 5 else "dressup" if op >= 0x20 else "box"
    if op in (0x08, 0x20):
        if kind == "box":
            category = struct.unpack_from("<I", data)[0]
            data = data[4:]
        else:
            category = struct.unpack_from("<H", data, 0x84 if gen == 5 else 0x8C)[0]
        serial = db.scalar(
            text("""
            INSERT INTO dwc.pkmn_terminal_gallery (kind,pid,category,data)
            VALUES (:kind,:pid,:category,:data) RETURNING serial
        """),
            {"kind": kind, "pid": pid, "category": category, "data": data},
        )
        return struct.pack("<2xQ", serial)
    category = struct.unpack_from("<I" if kind == "box" else "<H", data, 4)[0]
    rows = db.execute(
        text("""
        SELECT serial,pid,data FROM dwc.pkmn_terminal_gallery
        WHERE kind=:kind AND category=:category ORDER BY serial DESC LIMIT :limit
    """),
        {
            "kind": kind,
            "category": category,
            "limit": {"musical": 5, "dressup": 10, "box": 20}[kind],
        },
    ).all()
    result = bytearray(struct.pack("<2xI", len(rows)))
    for row in rows:
        if kind == "box":
            result.extend(struct.pack("<IIQ", row.pid, category, row.serial))
        else:
            result.extend(struct.pack("<IQ", row.pid, row.serial))
        result.extend(row.data)
    return bytes(result)


def _formats(gen: int, ranking: int, category: int) -> tuple[list[int], bool]:
    """Return matching metagames and whether to order by popularity."""
    if ranking:
        first = 1 if gen == 4 else 2
        cutoff = 15 if gen == 4 else 5
        if ranking == first:
            return list(range(cutoff)), True
        if ranking == first + 1:
            return list(range(cutoff, 256)), True
        return list(range(256)), False
    if gen == 4:
        spans = {
            0xFA: [0],
            0xFB: list(range(1, 7)),
            0xFC: [7],
            0xFD: list(range(8, 14)),
            0xFE: list(range(15)),
            0xFF: list(range(256)),
        }
        return spans.get(category, [category]), False
    if 0x28 <= category <= 0x2B:
        return [category, category + 0x40], False
    if category == 0x38:
        return list(range(0x38, 0x3C)), False
    return [category], False


def _upload_video(db: Session, gen: int, pid: int, data: bytes) -> bytes | None:
    header_len = 228 if gen == 4 else 196
    signature = b""
    if gen == 5:
        size = struct.unpack_from("<I", data, 6308)[0]
        if size > 256:
            return None
        signature = data[6312 : 6312 + size]
        data = data[:6308]
    header = data[:header_len]
    key = db.execute(text("SELECT nextval('dwc.pkmn_video_id')")).scalar_one()
    serial = _video_serial(key)
    db.execute(
        text("""
        INSERT INTO dwc.pkmn_terminal_videos (id,serial,gen,pid,header,data,signature,metagame,country,region,party)
        VALUES (:key,:serial,:gen,:pid,:header,:data,:signature,:metagame,:country,:region,:party)
    """),
        {
            "key": key,
            "serial": serial,
            "gen": gen,
            "pid": pid,
            "header": header,
            "data": data[header_len:],
            "signature": signature,
            "metagame": header[0xA6],
            "country": header[0x17],
            "region": header[0x18],
            "party": list(struct.unpack_from("<12H", header, 0x80)),
        },
    )
    return struct.pack("<2xQ", serial)


def _search_videos(db: Session, gen: int, data: bytes) -> bytes:
    ranking, species, category = struct.unpack_from("<IHB", data)
    if gen == 5 and not data[8]:
        category = 0xFF
    country, region = data[7:9] if gen == 4 else data[10:12]
    formats, popular = _formats(gen, ranking, category)
    # Decay while reading instead of refreshing the whole table as epochs roll over.
    rows = db.execute(
        text("""
        SELECT serial,pid,header FROM dwc.pkmn_terminal_videos
        WHERE gen=:gen AND metagame=ANY(:formats)
            AND (:ranked OR (
                (:species=65535 OR :species=ANY(party))
                AND (:country=255 OR country=:country) AND (:region=255 OR region=:region)
            ))
        ORDER BY CASE WHEN :popular THEN
            popularity * power(0.5::float8, extract(epoch FROM now()-observed_at)/604800.0)
        END DESC, id DESC LIMIT 30
    """),
        {
            "gen": gen,
            "formats": formats,
            "ranked": ranking != 0,
            "species": species,
            "country": country,
            "region": region,
            "popular": popular,
        },
    ).all()
    return struct.pack("<2xI", len(rows)) + b"".join(
        struct.pack("<IQ", row.pid, row.serial) + bytes(row.header) for row in rows
    )


def _video_event(db: Session, gen: int, serial: int, saved: bool) -> bytes:
    if serial > 999999999999:
        return _ERROR
    row = db.execute(
        text("""
        UPDATE dwc.pkmn_terminal_videos SET views=views+:view, saves=saves+:save,
            popularity=popularity*power(0.5::float8, extract(epoch FROM now()-observed_at)/604800.0)+1,
            observed_at=now()
        WHERE gen=:gen AND serial=:serial RETURNING pid,header,data
    """),
        {"serial": serial, "gen": gen, "view": int(not saved), "save": int(saved)},
    ).first()
    if row is None:
        return _ERROR
    if saved:
        return _OK
    return struct.pack("<2xIQ", row.pid, serial) + bytes(row.header) + bytes(row.data)


def _encode_teams(
    scores: dict[int, int], count: int, start: int, code: str, show_scores: bool
) -> bytes:
    teams = sorted(scores, key=lambda t: (-scores[t], t))[:count]
    for team in range(start, start + count):
        if len(teams) == count:
            break
        if team not in scores:
            teams.append(team)
    result = struct.pack(f"<{count}{code}", *teams)
    if show_scores:
        result += struct.pack(f"<{count}Q", *(scores.get(team, 0) for team in teams))
    return result


def _rankings(db: Session, pid: int, data: bytes) -> bytes:
    if data:
        db.execute(text("SELECT pg_advisory_xact_lock(1735685249, 12)"))
    periods = db.execute(
        text("""
        SELECT id,record_types, ends_at>now() AS active FROM dwc.pkmn_trainer_periods
        WHERE starts_at<=now() ORDER BY starts_at DESC LIMIT 2
    """)
    ).all()
    if len(periods) != 2 or not periods[0].active:
        return _ERROR
    current, previous = periods
    if not data:
        return _OK + bytes(current.record_types) + b"\x1c"
    month, trainer, species = struct.unpack_from("<2xBBH", data)
    entries = list(struct.iter_unpack("<II", data[12:]))
    if [kind for kind, _ in entries] != current.record_types:
        return _ERROR
    db.execute(
        text("""
        DELETE FROM dwc.pkmn_trainer_scores WHERE period IN
          (SELECT id FROM dwc.pkmn_trainer_periods WHERE ends_at <= now() AND id<>:previous)
    """),
        {"previous": previous.id},
    )
    retained = db.execute(
        text("""
        SELECT count(*) FROM dwc.pkmn_trainer_scores WHERE period<>:current OR pid<>:pid
    """),
        {"current": current.id, "pid": pid},
    ).scalar_one()
    if retained + len(entries) > 65536:
        return _ERROR
    db.execute(
        text("""
        INSERT INTO dwc.pkmn_trainer_scores
          (period,pid,trainer_class,birth_month,species,record_type,score)
        VALUES (:period,:pid,:trainer,:month,:species,:kind,:score)
        ON CONFLICT (period,pid,record_type) DO UPDATE SET
          trainer_class=excluded.trainer_class, birth_month=excluded.birth_month,
          species=excluded.species,score=excluded.score
    """),
        [
            {
                "period": current.id,
                "pid": pid,
                "trainer": trainer,
                "month": month,
                "species": species,
                "kind": kind,
                "score": score,
            }
            for kind, score in entries
        ],
    )
    groups: dict[tuple[int, int, int], dict[int, int]] = defaultdict(dict)
    rows = db.execute(
        text("""
        SELECT period, record_type, team.dimension, team.id, sum(score) AS total
        FROM dwc.pkmn_trainer_scores
        CROSS JOIN LATERAL (VALUES (1,trainer_class),(2,birth_month),(3,species)) AS team(dimension,id)
        WHERE period IN (:current,:previous)
        GROUP BY period,record_type,team.dimension,team.id
    """),
        {"current": current.id, "previous": previous.id},
    )
    for row in rows:
        groups[row.period, row.record_type, row.dimension][row.id] = int(row.total)
    result = bytearray(_OK)
    for period in (previous, current):
        for kind in period.record_types:
            result.extend(struct.pack("<I", kind))
            for dimension, count, start, fmt in (
                (1, 16, 0, "B"),
                (2, 12, 1, "B"),
                (3, 20, 1, "H"),
            ):
                result.extend(
                    _encode_teams(
                        groups[period.id, kind, dimension],
                        count,
                        start,
                        fmt,
                        not period.active,
                    )
                )
    return bytes(result)


def handle(db: Session, request: Request) -> Response:
    if request.method != "TCP" or request.path not in ("/gen4", "/gen5"):
        return Response(status=404)
    gen = 4 if request.path == "/gen4" else 5
    packet = request.body
    if len(packet) < 320 or struct.unpack_from("<I", packet)[0] != len(packet):
        return Response(status=400)
    op = packet[4]
    sizes = _GEN4_SIZES if gen == 4 else _GEN5_SIZES
    if sizes.get(op) != len(packet):
        return Response(status=400)
    if gen == 4:
        packet = crypt_gen4(packet)
    pid = struct.unpack_from("<I", packet, 8)[0]
    data = packet[0x140:]
    if op < 0xD8:
        body = _gallery(db, gen, op, pid, data)
    elif gen == 4 and op >= 0xF0:
        body = _rankings(db, pid, data)
    elif op in (0xD8, 0xF0):
        body = _upload_video(db, gen, pid, data)
        if body is None:
            return Response(status=400)
    elif op in (0xD9, 0xF1):
        body = _search_videos(db, gen, data)
    else:
        serial = struct.unpack_from("<Q", data)[0]
        body = _video_event(db, gen, serial, op in (0xDB, 0xF3))
    result = struct.pack("<IBB", len(body) + 6, op, packet[5]) + body
    return Response(body=crypt_gen4(result) if gen == 4 else result)
