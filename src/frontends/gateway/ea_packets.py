import re
from urllib.parse import parse_qs

from core.contracts.ea.blaze import FireFrame
from core.contracts.ea.packets import Ladder, Observation, Redirect
from core.contracts.gateway import Request, Response


def checksum(payload: bytes) -> bytes:
    value = 0
    for byte in payload:
        value = (((value << 1) | (value >> 31)) + byte) & 0xFFFFFFFF
    return value.to_bytes(4, "big")


_NUMERIC = (b"seed", b"slotNum", b"winningTeam", b"duration", b"ladderPort")
_FLAGS = (b"sawDesync", b"sawGameEnd", b"disconEnd", b"isQM")
_STATS = (
    b"playerID",
    b"locale",
    b"unitsKilled",
    b"unitsLost",
    b"unitsBuilt",
    b"buildingsKilled",
    b"buildingsLost",
    b"buildingsBuilt",
    b"fps",
    b"cash",
    b"capturedTech",
    b"discon",
)


def _integer(value: bytes) -> int:
    if not re.fullmatch(rb"[+-]?[0-9]+", value):
        raise ValueError("Missing decimal value")
    number = int(value)
    if not -(1 << 63) <= number < 1 << 63:
        raise ValueError("Integer out of bounds")
    return number


def valid_report(body: bytes) -> bool:
    """Keep names in the client's code page. Only the keys and numbers are ASCII."""
    if (
        not 16 <= len(body) <= 16384
        or body[-16:] != b",size=%010d" % len(body)
        or re.search(rb"[\x00-\x1f\x7f]", body)
    ):
        return False
    fields = {}
    for field in body.split(b","):
        key, eq, value = field.partition(b"=")
        if (
            not eq
            or len(value) > 1024
            or not 1 <= len(key) <= 32
            or not key.isalnum()
            or key in fields
        ):
            return False
        fields[key] = value
    try:
        for key in _NUMERIC:
            _integer(fields[key])
        if any(fields[key] not in (b"0", b"1") for key in _FLAGS):
            return False
        count = _integer(fields[b"numPlayers"])
        if not 1 <= count <= 8 or not fields[b"map"] or not fields[b"ladderIP"]:
            return False
        for index in range(count):
            suffix = str(index).encode()
            if b"player" + suffix not in fields or b"side" + suffix not in fields:
                return False
            for stat in _STATS:
                _integer(fields[stat + suffix])
            # The released Zero Hour client omits teamN.
            if b"team" + suffix in fields:
                _integer(fields[b"team" + suffix])
    except (KeyError, ValueError):
        return False
    return True


def exchange(name: str, request: Request, call) -> Response:
    clean = request.model_copy(update={"query": "", "body": b""})
    if name == "BlazeRedirector":
        if request.method in ("OPEN", "CLOSE"):
            return Response()
        if request.method != "TCP":
            return Response(status=405, close=True)
        try:
            frame = FireFrame.parse(request.body)
        except ValueError:
            return Response(status=400, close=True)
        if (frame.message_type, frame.component, frame.command) != (0, 5, 1):
            return Response()
        reply = call(clean, Redirect())
        if reply.status != 200:
            return reply
        packet = frame.model_copy(
            update={"message_type": 1, "error": 0, "payload": reply.body}
        )
        return Response(body=packet.build())
    if name == "CNCMangler":
        packet = bytearray(request.body)
        if (
            request.method != "UDP"
            or len(packet) != 20
            or packet[16] not in (12, 43)
            or checksum(request.body[4:]) != packet[:4]
        ):
            return Response()
        reply = call(clean, Observation(multiple=bool(packet[17])))
        from ipaddress import IPv4Address

        for delivery in reply.deliveries:
            packet[8:10] = request.client_port.to_bytes(2, "big")
            packet[12:16] = IPv4Address(delivery.host).packed
            packet[16] = 44
            packet[:4] = checksum(bytes(packet[4:]))
            delivery.body = bytes(packet)
        return reply
    data = Ladder()
    if request.method == "TCP":
        if valid_report(request.body):
            data.report = request.body
    elif request.path == "/software/launch/arcadecount2.dll":
        try:
            data.names = parse_qs(
                request.query, keep_blank_values=True, max_num_fields=64
            ).get("svcname", [])
        except ValueError:
            return Response(status=400)
    return call(clean, data)
