"""Per-socket Medius handshake, encryption and command decoding."""

import math
import re
import secrets
import time
from ipaddress import IPv4Address
from struct import pack, unpack_from

from pydantic import BaseModel, ConfigDict, Field

from core.contracts.gateway import Delivery, Request, Response
from core.contracts.listeners import ENDPOINTS
from core.contracts.sony_computer_entertainment.commands import Command, Push, Reply
from core.settings import runtime_options

from .wire import (
    MAX_PAYLOAD,
    connect,
    fixed,
    frame,
    parse,
    rsa_decrypt,
    rsa_encrypt,
    seal,
    unseal,
)


def _prime() -> int:
    # The legacy PS3 hello mandates two 256-bit primes with exponent 17.
    while True:
        n = secrets.randbits(256) | (3 << 254) | 1
        if n % 17 == 1 or any(
            n % p == 0 for p in (3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
        ):
            continue
        d = n - 1
        rounds = 0
        while d % 2 == 0:
            rounds += 1
            d //= 2
        for _ in range(32):
            x = pow(secrets.randbelow(n - 3) + 2, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(rounds - 1):
                x = x * x % n
                if x == n - 1:
                    break
            else:
                break
        else:
            return n


def key_pair() -> tuple[int, int]:
    p, q = _prime(), _prime()
    while p == q:
        q = _prime()
    return p * q, pow(17, -1, math.lcm(p - 1, q - 1))


def _ps3_title(hello: bytes) -> int:
    # The last CN in the optional DER sequence belongs to the title. This
    # hint is used only for unknown app ids, never for authentication.
    for start in range(4, len(hello) - 3):
        if hello[start : start + 2] != b"\x30\x82":
            continue
        end = start + 4 + int.from_bytes(hello[start + 2 : start + 4], "big")
        if end > len(hello):
            continue
        der = hello[start:end]
        if not re.search(rb"\x02\x41\x00.{64}\x02\x03\x01\x00\x01", der, re.DOTALL):
            break
        title = b""
        for match in re.finditer(rb"\x55\x04\x03[\x13\x0c]([\x00-\x7f])", der):
            stop = match.end() + match[1][0]
            if stop <= len(der):
                title = der[match.end() : stop]
        return 11354 if title.startswith(b"Ratchet HD PS3") else 0
    return 0


class Channel(BaseModel):
    model_config = ConfigDict(
        ser_json_bytes="base64", val_json_bytes="base64", hide_input_in_errors=True
    )

    service: str
    connection_id: str
    client_index: int = 0
    count: int = 1
    version: int = 108
    app_id: int = 0
    session_key: str = Field(default="", repr=False)
    access_key: str = Field(default="", repr=False)
    account_id: int | None = None
    encrypted: bool = False
    established: bool = False
    game_key: bytes = Field(default=b"", repr=False)
    peer_key: bytes = Field(default=b"", repr=False)
    ps3: bool = False
    stage: str = "hello"
    modulus: int = 0
    exponent: int = Field(default=0, repr=False)

    def decode(self, packet: bytes) -> tuple[int, bytes]:
        tag, data, digest = parse(packet)
        if self.service == "mls" and self.established and tag == 5 and not digest:
            return tag, data
        if digest or self.encrypted:
            data = unseal(self.peer_key, data, digest, 3, self.ps3)
        return tag, data

    def encode(self, tag: int, data: bytes, *, peer: bool = False) -> bytes:
        if not self.encrypted or (self.service == "mls" and tag == 5):
            return frame(tag, data)
        if self.ps3 or peer:
            return frame(tag, *seal(self.peer_key, data, 3, self.ps3))
        return frame(tag, *seal(self.game_key, data, 1))

    def _hello(self, data: bytes) -> bytes:
        if len(data) < 4:
            raise ValueError("Incomplete ClientHello")
        self.version = unpack_from("<H", data, 2)[0]
        self.stage = "key"
        if self.service != "mas" or self.version < 112:
            return frame(0x25, pack("<HH4x", self.version, 1))
        self.ps3 = True
        try:
            with open(runtime_options.get("UNISPY_MAS_PS3_HELLO_FILE", ""), "rb") as f:
                cert = bytearray(f.read(MAX_PAYLOAD + 1))
        except OSError as exc:
            raise ValueError("PS3 hello template unavailable") from exc
        if not 0x194 + 64 <= len(cert) <= MAX_PAYLOAD:
            raise ValueError("Bad PS3 certificate template")
        self.modulus, self.exponent = key_pair()
        cert[0x194 : 0x194 + 64] = self.modulus.to_bytes(64, "big")
        self.app_id = _ps3_title(data)
        return frame(0x25, bytes(cert))

    def _exchange(self, data: bytes, digest: bytes) -> bytes:
        n, d = self.modulus, self.exponent
        if not self.ps3:
            n = int(runtime_options.get("UNISPY_MEDIUS_RSA_N", "0"))
            d = int(runtime_options.get("UNISPY_MEDIUS_RSA_D", "0"))
        client = int.from_bytes(rsa_decrypt(n, d, data, digest, self.ps3), "little")
        if client.bit_length() < 508:
            raise ValueError("Bad client key")
        self.modulus = self.exponent = 0
        self.peer_key = (1 + secrets.randbelow(client - 1)).to_bytes(64, "little")
        self.game_key = secrets.token_bytes(64)
        self.encrypted = True
        self.stage = "connect"
        return frame(0x13, *rsa_encrypt(client, self.peer_key, self.ps3))

    def handshake(self, request: Request) -> bytes | None:
        if self.established:
            return None
        tag, raw, digest = parse(request.body)
        if tag == 0x24 and not digest and self.stage == "hello":
            return self._hello(raw)
        if tag == 0x12 and self.stage in ("hello", "key"):
            return self._exchange(raw, digest)
        if self.service == "dme":
            return None
        # UYA clients present the MAS ticket directly to MLS. This is
        # accepted only before key exchange and still needs MLS validation.
        if (
            self.service == "mls"
            and tag == 0
            and not digest
            and self.stage in ("hello", "key")
        ):
            self.stage = "connect"
        elif not self.encrypted:
            raise ValueError("Missing key exchange")
        _, data = self.decode(request.body)
        done = pack("<H", self.count)
        if tag == 0 and self.stage == "connect":
            major, minor, app_id, session_key, access_key = connect(data)
            if self.service == "mls":
                self.session_key, self.access_key = session_key, access_key
            self.app_id = app_id or self.app_id
            if self.ps3:
                self.stage = "require"
                return self.encode(0x22, pack("<Bh", 0, 584), peer=True)
            accept = pack(
                "<BBBHH", major, minor, 16, self.client_index, self.count
            ) + fixed(request.client_ip, 16)
            self.established = True
            return (
                (self.encode(0x14, self.game_key, peer=True) if self.encrypted else b"")
                + self.encode(7, accept, peer=True)
                + self.encode(0x1A, done, peer=True)
            )
        if tag == 0x23 and data and self.stage == "require":
            self.stage = "ready"
            accept = pack(
                "<HIH4s",
                0,
                0x10EC + self.client_index,
                self.count,
                IPv4Address(request.client_ip).packed,
            )
            return self.encode(7, accept, peer=True)
        if tag == 0x21 and self.stage == "ready":
            self.established = True
            return self.encode(0x1A, done, peer=True) + self.encode(
                0x1F, pack("<I4x", int(time.time())), peer=True
            )
        raise ValueError("Unexpected Medius handshake")


def _frames(raw: bytes):
    pos = 0
    while pos < len(raw):
        if len(raw) - pos < 3 or raw[pos] & 128:
            raise ValueError("Invalid plain SCE-RT batch")
        end = pos + 3 + unpack_from("<H", raw, pos + 1)[0]
        tag, payload, _ = parse(raw[pos:end])
        yield tag, payload
        pos = end


def _encode(ch: Channel, reply: Reply, peer: bool = False) -> bytes:
    return b"".join(
        ch.encode(item.tag, item.payload, peer=peer) for item in reply.records
    )


def _plain(reply: Reply) -> bytes:
    return b"".join(frame(item.tag, item.payload) for item in reply.records)


def _set_tag(push: Push):
    if push.event:
        push.tag = {"joined": 8, "left": 9, "message": 3}[push.event]


def _push_body(push: Push) -> bytes:
    """Encode the authenticated source before framing for the target socket."""
    source = push.source
    if source is None:
        return push.body
    prefix = pack("<H", source.player_id)
    if push.tag == 3:
        return prefix + push.body
    if push.tag in (8, 9):
        return (
            prefix + fixed(source.peer_ip, 16) + (bytes(64) if push.tag == 8 else b"")
        )
    raise ValueError("Unexpected Medius relay tag")


def _udp(name, packet, switcher):
    if packet.path == "/nat":
        if len(packet.body) != 4 or packet.body[-1] == 0xD4:
            return Response()
        return Response(
            body=Reply.model_validate(
                switcher.invoke(packet, Command(operation="", payload=packet.body))
            ).body
        )
    # Validate the entire datagram before the first binding or relay mutation.
    commands = []
    try:
        for tag, data in _frames(packet.body):
            if len(commands) >= 64:
                return Response()
            commands.append(Command(operation="", tag=tag, payload=data))
    except ValueError:
        return Response()
    result = Response()
    for command in commands:
        if command.tag not in (2, 3, 4, 5, 22):
            continue
        if command.tag == 5:
            result.body += frame(5, command.payload)
            continue
        reply = Reply.model_validate(switcher.invoke(packet, command))
        result.body += _plain(reply)
        for push in reply.deliveries:
            _set_tag(push)
            if push.tag is not None:
                push.body = frame(push.tag, _push_body(push))
            result.deliveries.append(
                Delivery.model_validate(
                    push.model_dump(exclude={"tag", "source", "event"})
                )
            )
    return result


def _uint(value: str, limit: int = 2**31 - 1) -> int:
    if not value.isascii() or not value.isdecimal() or int(value) > limit:
        raise ValueError("Out of range")
    return int(value)


def exchange(name: str, packet: Request, switcher, channels=None) -> Response:
    channels = {} if channels is None else channels
    service = ENDPOINTS[name].module
    key = (service, packet.connection_id)

    def call(request, command):
        return Reply.model_validate(switcher.invoke(request, command))

    def close():
        channels.pop(key, None)
        reply = call(
            packet.model_copy(update={"method": "CLOSE"}),
            Command(
                operation="",
            ),
        )
        reply.close = True
        return finish(reply)

    def finish(reply: Reply) -> Response:
        if reply.resource is not None:
            import json

            reply.body = json.dumps(reply.resource, separators=(",", ":")).encode()
            reply.headers["content-type"] = "application/json"
        deliveries = []
        for delivery in reply.deliveries:
            _set_tag(delivery)
            if delivery.connection_id and delivery.tag is not None:
                target = channels.get((service, delivery.connection_id))
                if target is None:
                    continue
                delivery.body = target.encode(delivery.tag, _push_body(delivery))
            deliveries.append(
                Delivery.model_validate(
                    delivery.model_dump(exclude={"tag", "source", "event"})
                )
            )
        return Response(
            body=reply.body,
            deliveries=deliveries,
            close=reply.close,
            status=reply.status,
            headers=reply.headers,
        )

    if packet.method == "UDP":
        return _udp(name, packet, switcher)
    if name == "MUISApi":
        import json
        from urllib.parse import parse_qsl

        command = Command(operation="", oversized=len(packet.body) > 65536)
        try:
            from urllib.parse import unquote

            if packet.path.startswith("/accounts/by-name/"):
                command.application.name = unquote(packet.path.split("/", 3)[3])
            elif packet.path.startswith(
                ("/accounts/", "/clans/", "/leaderboards/players/around/")
            ):
                parts = packet.path.split("/")
                command.resource_id = _uint(
                    parts[4] if parts[1] == "leaderboards" else parts[2]
                )
            raw = dict(parse_qsl(packet.query, max_num_fields=24))
            limits = {
                "app_id": 2**31 - 1,
                "stat_index": 2**31 - 2,
                "size": 1000,
                "start": 2**31 - 1,
            }
            command.parameters = {
                key: _uint(raw[key], limit)
                for key, limit in limits.items()
                if key in raw
            }
        except ValueError:
            command.parameters = None
        if packet.method == "POST" and not command.oversized:
            try:
                value = json.loads(packet.body, parse_constant=lambda _: None)
                if isinstance(value, dict):
                    command.stats = value
            except (ValueError, RecursionError):
                pass
        return finish(
            call(packet.model_copy(update={"query": "", "body": b""}), command)
        )
    if packet.method == "CLOSE":
        return close()
    ch = channels.get(key)
    if packet.method == "OPEN" or ch is None:
        initial = call(
            packet.model_copy(update={"method": "OPEN"}),
            Command(
                operation="",
            ),
        )
        if initial.close:
            return finish(initial)
        ch = Channel(
            service=service,
            connection_id=packet.connection_id,
            client_index=initial.client_index,
            count=initial.count,
        )
        channels[key] = ch
        if packet.method == "OPEN":
            return finish(initial)
    if packet.method == "TICK":
        return finish(
            call(
                packet,
                Command(
                    operation="",
                ),
            )
        )
    try:
        tag, raw, _ = parse(packet.body)
        if tag in (1, 32):
            return close()
        flight = ch.handshake(packet)
        if flight is not None:
            if not ch.established:
                return Response(body=flight)
            reply = call(
                packet,
                Command(
                    operation="",
                    tag=0,
                    app_id=ch.app_id,
                    version=ch.version,
                    session_key=ch.session_key,
                    access_key=ch.access_key,
                ),
            )
            if reply.close:
                channels.pop(key, None)
            else:
                reply.body = flight
            return finish(reply)
        if tag == 5 and service in ("mas", "muis"):
            payload = raw
        else:
            tag, payload = ch.decode(packet.body)
    except ValueError:
        return close()
    admitting = service == "dme" and not ch.established
    if admitting and tag not in (0, 21):
        return close()
    data = Command(operation="", tag=tag, payload=payload)
    if len(payload) >= 2:
        data.application.code = int.from_bytes(payload[:2], "little")
    if not switcher.identify("TCP", packet.path, data):
        return Response()
    if tag == 5:
        return Response(
            body=frame(5, payload)
            if service in ("mas", "muis")
            else ch.encode(5, payload)
        )
    reply = call(packet, data)
    if admitting and not reply.close:
        ch.established = True
        keys = (
            ch.encode(20, ch.game_key, peer=True)
            if ch.encrypted
            else frame(20, bytes(64)) + frame(19, bytes(64))
        )
        reply.body = keys + _encode(ch, reply, peer=True)
    elif reply.records:
        reply.body = (
            _plain(reply)
            if tag == 5 and service in ("mas", "muis")
            else _encode(ch, reply)
        )
    if reply.close:
        channels.pop(key, None)
    return finish(reply)
