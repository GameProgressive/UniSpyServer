import struct

from core.contracts.nintendo_wifi_connection.http import Request, Response
from core.contracts.nintendo_wifi_connection.pokemon import Terminal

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


def crypt_gen4(packet: bytes) -> bytes:
    offset = packet[0] + packet[4]
    return packet[:5] + bytes(
        value ^ _PAD[(i + offset) & 255] for i, value in enumerate(packet[5:], 5)
    )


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


def exchange(request: Request, send) -> Response:
    if request.method != "TCP" or request.path not in ("/gen4", "/gen5"):
        return Response(status=400)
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
    command = Terminal(pid=pid, generation=gen, action="view")
    if op < 0xD8:
        kind = "musical" if gen == 5 else "dressup" if op >= 0x20 else "box"
        command.gallery = kind
        command.action = "publish" if op in (8, 32) else "browse"
        if op in (8, 32):
            if kind == "box":
                category = struct.unpack_from("<I", data)[0]
                data = data[4:]
            else:
                category = struct.unpack_from("<H", data, 0x84 if gen == 5 else 0x8C)[0]
            command.content = data
        else:
            category = struct.unpack_from("<I" if kind == "box" else "<H", data, 4)[0]
        command.category = category
    elif gen == 4 and op >= 0xF0:
        command.action = "rankings"
        if data:
            command.month, command.trainer, command.species = struct.unpack_from(
                "<2xBBH", data
            )
            command.entries = list(struct.iter_unpack("<II", data[12:]))
    elif op in (0xD8, 0xF0):
        command.action = "upload"
        header_len = 228 if gen == 4 else 196
        signature = b""
        if gen == 5:
            size = struct.unpack_from("<I", data, 6308)[0]
            if size > 256:
                return Response(status=400)
            signature = data[6312 : 6312 + size]
            data = data[:6308]
        header = data[:header_len]
        command.header = header
        command.signature = signature
        command.content = data[header_len:]
        command.metagame = header[0xA6]
        command.country, command.region = header[0x17:0x19]
        command.party = list(struct.unpack_from("<12H", header, 0x80))
    elif op in (0xD9, 0xF1):
        ranking, species, category = struct.unpack_from("<IHB", data)
        if gen == 5 and not data[8]:
            category = 0xFF
        country, region = data[7:9] if gen == 4 else data[10:12]
        command.action = "search"
        command.formats, command.popular = _formats(gen, ranking, category)
        command.ranked = bool(ranking)
        command.species = species
        command.country, command.region = country, region
    else:
        command.action = "save" if op in (0xDB, 0xF3) else "view"
        command.serial = struct.unpack_from("<Q", data)[0]
    if op in (0xD8, 0xF0) and not (gen == 4 and op >= 0xF0):
        from .encoding import _video_serial

        reservation = send(Terminal(action="upload", generation=gen, pid=command.pid))
        if reservation.status != 200 or not getattr(reservation, "sequence", None):
            return Response(
                status=reservation.status if reservation.status != 200 else 502
            )
        command.sequence = reservation.sequence
        command.serial = _video_serial(reservation.sequence)
    reply = send(command)
    if reply.status != 200:
        return reply
    body = reply.body
    result = struct.pack("<IBB", len(body) + 6, op, packet[5]) + body
    return Response(body=crypt_gen4(result) if gen == 4 else result)
