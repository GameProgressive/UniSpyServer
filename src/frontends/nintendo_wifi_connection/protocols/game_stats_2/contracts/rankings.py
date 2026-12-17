import base64
import struct
from urllib.parse import parse_qsl

from core.contracts.nintendo_wifi_connection.http import Request, Response
from core.contracts.nintendo_wifi_connection.rankings import (
    MAX_CATEGORY,
    MAX_FRIENDS,
    MAX_USER_DATA,
    Codec,
    Mode,
    Query,
    TitleKey,
    Upload,
)


def decrypt(key: TitleKey | Codec, encoded: str) -> bytes:
    # At most 28 bytes of header and 764 bytes of opaque player data.
    if len(encoded) > 1056:
        raise ValueError("Oversized request")
    raw = base64.b64decode(encoded, altchars=b"-_", validate=True)
    if len(raw) < 24 or base64.urlsafe_b64encode(raw).decode() != encoded:
        raise ValueError("Invalid packet encoding")

    # The checksum is the sole big-endian field. Its low word, after
    # removing the title constant, initializes the stream generator.
    checksum = int.from_bytes(raw[:4], "big") ^ key.secret
    seed = (checksum & 0xFFFF) * 0x10001
    data = bytearray(raw[4:])
    for i in range(len(data)):
        seed = (seed * key.multiplier + key.increment) % key.modulus
        data[i] ^= (seed >> 16) & 255
    if sum(data) != checksum:
        raise ValueError("Invalid checksum")
    return bytes(data)


def decode(
    key: TitleKey | Codec, endpoint: str, pid: int, encoded: str
) -> Query | Upload:
    data = decrypt(key, encoded)
    if int.from_bytes(data[:4], "little") != pid:
        raise ValueError("Wrong profile ID")
    if endpoint.endswith("2.asp"):
        if len(data) < 24 or int.from_bytes(data[4:8], "little") != len(data) - 8:
            raise ValueError("Invalid v2 packet length")
        data = data[8:]
    else:
        data = data[4:]

    region, category, value, size = struct.unpack_from("<IIiI", data)
    params = data[16:]
    if not region or category > MAX_CATEGORY or size > len(params):
        raise ValueError("Invalid region, category or length")
    if endpoint.startswith("put"):
        if size > MAX_USER_DATA:
            raise ValueError("Oversized player data")
        return Upload(region, category, value, params[:size])

    mode = Mode(value)
    if size != len(params) or size % 4:
        raise ValueError("Invalid ranking block")
    if mode == Mode.ORDER:
        if size != 8:
            raise ValueError("Invalid order block")
        sort, since = struct.unpack("<II", params)
        limit, friends = 1, []
    else:
        maximum = 12 + MAX_FRIENDS * 4 if mode == Mode.FRIENDS else 12
        if not 12 <= size <= maximum:
            raise ValueError("Invalid ranking mode size")
        sort, limit, since = struct.unpack_from("<III", params)
        low = 1 if mode == Mode.TOP else 2
        high = MAX_FRIENDS + 1 if mode == Mode.FRIENDS else 30
        if not low <= limit <= high:
            raise ValueError("Invalid ranking limit")
        friends = list(
            dict.fromkeys(
                friend
                for (friend,) in struct.iter_unpack("<I", params[12:])
                if friend and friend != pid
            )
        )
    if sort not in (0, 1):
        raise ValueError("Unknown sort order")
    return Query(region, category, mode, bool(sort), limit, since, friends)


def exchange(request: Request, path: str, post) -> Response:
    envelope = request.model_dump(mode="json", exclude={"query", "body"})
    fields: dict[str, str] = {}
    try:
        for name, value in parse_qsl(
            request.query, keep_blank_values=True, max_num_fields=32
        ):
            fields.setdefault(name, value)
    except ValueError:
        return Response(
            status=400,
            body=b"invalid Gamestats2 query",
            headers={
                "Content-Type": "text/html",
                "Server": "GSTPRDSTATSWEB2",
                "X-Powered-By": "ASP.NET",
            },
        )
    encoded = fields.pop("data", None)
    envelope["fields"] = fields
    if (
        "hash" in fields
        and encoded is not None
        and "/client/" in request.path
        and request.method == "GET"
    ):
        # Private lookup over the authenticated DWC route. Never forward its body.
        lookup = post(path, dict(envelope, prepare=True))
        if lookup.status != 200:
            return Response(status=lookup.status)
        if len(lookup.body) != 16:
            return Response(status=502)
        codec = Codec(*struct.unpack(">4I", lookup.body))
        envelope["has_data"] = True
        try:
            command = decode(
                codec,
                request.path.rsplit("/", 1)[1],
                int(fields.get("pid", "")),
                encoded,
            )
            if isinstance(command, Upload):
                envelope["upload"] = [
                    *command[:3],
                    base64.urlsafe_b64encode(command.data).decode(),
                ]
            else:
                envelope["ranking"] = list(command)
        except ValueError:
            pass  # The backend must consume even a failed challenge.
    from core.contracts.nintendo_wifi_connection.rankings import GameStats2Result

    result = post(path, envelope)
    if isinstance(result, GameStats2Result) and result.proof is not None:
        return Response(
            status=result.status,
            headers=result.headers,
            body=result.body + result.proof.encode("ascii"),
        )
    return Response.model_validate(result, from_attributes=True)
