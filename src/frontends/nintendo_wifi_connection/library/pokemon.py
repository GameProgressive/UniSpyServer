import hashlib
import secrets
import base64
import binascii
import struct
from itertools import permutations
from urllib.parse import parse_qs

from core.contracts.nintendo_wifi_connection.http import Request, Response
from core.contracts.nintendo_wifi_connection.pokemon import Query, Record
from core.settings import runtime_options


def sign_token(key: str, token: str) -> str:
    return hashlib.sha1((key + token).encode()).hexdigest()


def dispatch(query: Query, path, envelope, post, setting: str):
    from frontends.verification import challenges

    key = runtime_options.get(setting, "")
    envelope["configured"] = bool(key)
    token = None
    if key and query.proof is None and not query.error:
        token = secrets.token_hex(16)
        envelope["lease_id"] = challenges.issue(
            setting, envelope["path"], str(query.pid), sign_token(key, token)
        )
    elif query.proof is not None:
        envelope.pop("proof", None)
        envelope["redeem_lease"] = True
        envelope["lease_id"] = challenges.consume(
            setting, envelope["path"], str(query.pid), query.proof
        )
    response = post(path, envelope)
    if token and response.status == 200 and response.body == b"":
        response.body = token.encode()
    return response


_SEED_MASK = 0x4A3B2C1D


def _transform(seed: int, data: bytes) -> bytes:
    state = seed | (seed << 16)
    output = bytearray(len(data))
    for i, value in enumerate(data):
        state = (69 * state + 4369) & 0x7FFFFFFF
        output[i] = value ^ ((state >> 16) & 255)
    return bytes(output)


def encode_payload(pid: int, body: bytes) -> str:
    data = pid.to_bytes(4, "little") + body
    seed = sum(data) & 0xFFFFFFFF
    header = (seed ^ _SEED_MASK).to_bytes(4, "big")
    return base64.urlsafe_b64encode(header + _transform(seed, data)).decode("ascii")


def decode_payload(pid: int, value: str) -> bytes:
    """Decode strict, padded URL-safe Base64 or raise a protocol error."""
    try:
        raw = base64.b64decode(value, altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("data length") from exc
    if len(raw) < 8 or base64.urlsafe_b64encode(raw).decode("ascii") != value:
        raise ValueError("data length")
    seed = int.from_bytes(raw[:4], "big") ^ _SEED_MASK
    data = _transform(seed, raw[4:])
    if int.from_bytes(data[:4], "little") != pid:
        raise ValueError("pid")
    if (sum(data) & 0xFFFFFFFF) != seed:
        raise ValueError("check sum")
    return data[4:]


def parse(request: Request) -> Query | Response:
    try:
        params = parse_qs(request.query, keep_blank_values=True, max_num_fields=16)
    except ValueError:
        return Response(
            body=b"invalid query",
            status=400,
            headers={"Content-Type": "text/plain; charset=utf-8"},
        )
    if any(len(params.get(k, ())) > 1 for k in ("pid", "data", "hash")):
        return Response(
            body=b"duplicate parameter",
            status=400,
            headers={"Content-Type": "text/plain; charset=utf-8"},
        )
    if "pid" not in params:
        return Query(error="pid")
    value = params["pid"][0]
    if (
        len(value) > 10
        or not value.isascii()
        or not value.isdecimal()
        or int(value) > 0xFFFFFFFF
    ):
        return Response(
            body=b"invalid pid",
            status=400,
            headers={"Content-Type": "text/plain; charset=utf-8"},
        )
    pid = int(value)

    if "hash" not in params and "data" not in params:
        return Query(pid=pid)
    if "hash" not in params or "data" not in params:
        return Query(pid=pid, error="data length")
    proof = params["hash"][0]
    try:
        body = decode_payload(pid, params["data"][0])
        data = Query(pid=pid, proof=proof, payload=b"", size=len(body))
        path = request.path
        gen4 = path.startswith("/pokemondpds/")
        if path.endswith("/search.asp") and len(body) in (7, 8):
            data.search = struct.unpack_from("<HBBBxB", body)
            if len(body) == 8:
                data.country = body[7]
        elif path.endswith(("/exchange.asp", "/post.asp")) and len(body) >= (
            292 if gen4 else 296
        ):
            size = 292 if gen4 else 296
            from frontends.nintendo_wifi_connection.protocols.pokemon_global_trade_station.contracts.records import (
                deposit,
                exchange_flag,
            )
            import time

            gen = 4 if gen4 else 5
            data.payload = (
                deposit(gen, body[:size], pid, int(time.time()))
                if path.endswith("/post.asp")
                else body[:size]
            )
            data.country = body[0x11E if gen4 else 0x120]
            data.exchanged = bool(body[exchange_flag(gen)])
            data.criteria = struct.unpack_from("<HBBHBBB", body, 0xEC)
            data.target = int.from_bytes(body[size : size + 4], "little")
        elif path.endswith("/checkProfile.asp") and len(body) == 168:
            data.payload = body[4:]
            data.echo = body[16:]
        elif path.endswith("/submitQuestionnaire.asp") and len(body) == 44:
            data.questionnaire = struct.unpack("<i16siiiIiHH", body)
        elif path.endswith("/download.asp") and len(body) == 2:
            data.rank, data.room = body
        elif path.endswith("/upload.asp") and len(body) == (239 if gen4 else 388):
            size = 228 if gen4 else 240
            data.rank, data.room, data.wins = body[size : size + 3]
            if data.wins == 7:
                offset = 0xA8 if gen4 else 0xB4
                data.leader = body[offset : offset + 34]
            data.payload = body[:size]
        elif path.endswith("/setProfile.asp"):
            data.payload = body
            data.special_profile = gen4 and body[98:] == bytes([255, 255])
        return data
    except ValueError as exc:
        return Query(pid=pid, proof=proof, error=str(exc))


_ORDERS = tuple(permutations(range(4)))
_RECORD_SIZE = 220


def parse_record(record: bytes) -> Record | None:
    if len(record) != _RECORD_SIZE:
        return None
    personality, checksum = struct.unpack_from("<I2xH", record)
    state = checksum
    words = []
    for encrypted in struct.unpack_from("<64H", record, 8):
        state = (state * 0x41C64E6D + 0x6073) & 0xFFFFFFFF
        words.append(encrypted ^ (state >> 16))
    if sum(words) & 0xFFFF != checksum:
        return None
    # The personality selects one of 24 orders for four 32-byte blocks.
    order = _ORDERS[((personality >> 13) & 31) % 24]
    blocks = struct.pack("<64H", *words)
    growth = order.index(0) * 32
    attacks = order.index(1) * 32
    species, item = struct.unpack_from("<HH", blocks, growth)
    moves = struct.unpack_from("<4H", blocks, attacks)

    return Record(
        species=species,
        item=item,
        moves=list(moves),
        ability=blocks[growth + 13],
        form=blocks[attacks + 24] >> 3,
        effort=sum(blocks[growth + 16 : growth + 22]),
    )


def records(request: Request):
    token, _, payload = request.body.partition(b"\0")
    try:
        token.decode("utf-8")
    except UnicodeDecodeError:
        return Response(status=400)
    if payload[:2] not in (b"\0\0", b"\0\1") or (len(payload) - 2) % _RECORD_SIZE:
        return Response(status=400)
    return [
        parse_record(payload[pos : pos + _RECORD_SIZE])
        for pos in range(2, len(payload), _RECORD_SIZE)
    ]
