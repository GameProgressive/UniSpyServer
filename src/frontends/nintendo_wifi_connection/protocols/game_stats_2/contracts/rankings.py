import base64
import hashlib
import re
import secrets
import string
import struct
from typing import NamedTuple
from urllib.parse import parse_qsl

from core.contracts.nintendo_wifi_connection.http import Request, Response
from core.contracts.nintendo_wifi_connection.rankings import (
    MAX_CATEGORY,
    MAX_FRIENDS,
    MAX_USER_DATA,
    Codec,
    Mode,
    Query,
    Upload,
)


class TitleKey(NamedTuple):
    salt: bytes
    multiplier: int
    increment: int
    modulus: int
    secret: int

    @classmethod
    def parse(cls, value: str) -> "TitleKey":
        if not value.isascii() or not re.fullmatch(r".{20}[0-9A-Fa-f]{32}", value):
            raise ValueError("Invalid GameStats2 title key")
        x, y, z, secret = struct.unpack(">4I", bytes.fromhex(value[20:]))
        if not z:
            raise ValueError("Zero GameStats2 modulus")
        return cls(value[:20].encode(), x, y, z, secret)

    def challenge_hash(self, token: bytes) -> str:
        return hashlib.sha1(self.salt + token).hexdigest()

    def response_proof(self, message: bytes) -> str:
        payload = self.salt + base64.urlsafe_b64encode(message) + self.salt
        return hashlib.sha1(payload).hexdigest()


# Only operator-supplied public compatibility material belongs in this catalog.
TITLE_KEYS: dict[str, str] = {}


def title_key(title: str) -> TitleKey | None:
    from core.settings import runtime_options

    configured: dict[str, TitleKey] = {}
    for item in runtime_options.get("UNISPY_DWC_GAMESTATS2_TITLES", "").split(","):
        if not item.strip():
            continue
        name, _, value = item.partition(":")
        name = name.strip().lower()
        if not re.fullmatch("[a-z0-9_-]+", name) or name in configured:
            raise ValueError("Invalid or duplicate title")
        configured[name] = TitleKey.parse(value.strip())
    if title in configured:
        return configured[title]
    return TitleKey.parse(TITLE_KEYS[title]) if title in TITLE_KEYS else None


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


from datetime import UTC, datetime

from core.contracts.nintendo_wifi_connection.rankings import UINT32_MAX

_ROUTE = re.compile(r"/([a-zA-Z0-9_-]+)/web/(client/(?:get|put)2?|admin/getcsv)\.asp")


def _uint(value: str, name: str, minimum: int = 0, maximum: int = UINT32_MAX) -> int:
    if not re.fullmatch(r"[0-9]{1,10}", value) or not minimum <= int(value) <= maximum:
        raise ValueError(f"invalid {name}")
    return int(value)


def _export_options(query):
    try:
        sort = query.get("sort", "0")
        if sort not in {"0", "1"}:
            raise ValueError("invalid sort")
        region = _uint(query.get("region", "255"), "region", 1)
        pid = _uint(query["pid"], "pid") if "pid" in query else None
        category = (
            _uint(query["category"], "category", 0, MAX_CATEGORY)
            if "category" in query
            else None
        )
        limit = _uint(query.get("limit", "100"), "limit", 1, 5000)
    except ValueError:
        raise
    since = 0
    if "since" in query:
        try:
            since = int(
                datetime.strptime(query["since"], "%Y-%m-%d-%H-%M-%S")
                .replace(tzinfo=UTC)
                .timestamp()
            )
        except ValueError:
            raise ValueError("invalid since")
    return sort == "1", region, pid, category, limit, since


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
    route = _ROUTE.fullmatch(request.path)
    headers = {
        "Content-Type": "text/html",
        "Server": "GSTPRDSTATSWEB2",
        "X-Powered-By": "ASP.NET",
    }
    if not route:
        return Response(status=404, body=b"unknown Gamestats2 route", headers=headers)
    if request.method != "GET":
        return Response(status=405, body=b"method not allowed", headers=headers)
    title = route[1].lower()
    envelope["title"] = title
    if route[2] == "admin/getcsv":
        envelope["action"] = "export"
        try:
            envelope["export_options"] = _export_options(fields)
        except ValueError as exc:
            return Response(status=400, body=str(exc).encode(), headers=headers)
        return Response.model_validate(post(path, envelope), from_attributes=True)
    envelope["action"] = route[2].split("/")[1]
    try:
        envelope["profile"] = _uint(fields.get("pid", ""), "profile")
    except ValueError:
        return Response(
            status=400, body=b"invalid Gamestats2 profile ID", headers=headers
        )
    try:
        codec = title_key(title)
    except ValueError:
        return Response(status=500, body=b"Gamestats2 configuration unavailable")
    if codec is None:
        return Response(status=404, body=b"unknown Gamestats2 title")
    from frontends.verification import challenges

    pid = fields.get("pid", "").lstrip("0") or "0"
    if "hash" not in fields:
        token = "".join(
            secrets.choice(string.ascii_letters + string.digits) for _ in range(32)
        ).encode()
        envelope["lease_id"] = challenges.issue(
            title, request.path, pid, codec.challenge_hash(token)
        )
        result = post(path, envelope)
        return Response(
            status=result.status,
            headers=result.headers,
            body=token if result.status == 200 else result.body,
        )
    supplied = fields.pop("hash")
    envelope["redeem_lease"] = True
    if encoded is not None:
        envelope["lease_id"] = challenges.consume(title, request.path, pid, supplied)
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
    result = post(path, envelope)
    body = result.body
    if result.status == 200:
        body += codec.response_proof(body).encode("ascii")
    return Response(status=result.status, headers=result.headers, body=body)
