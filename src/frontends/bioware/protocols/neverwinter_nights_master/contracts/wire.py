"""Compatibility with the original NWN account enrollment and login protocol."""

import math
import struct
from functools import lru_cache
from pathlib import Path

from Crypto.PublicKey import RSA
from Crypto.Util.number import getPrime

from core.contracts.gateway import Request, Response
from core.contracts.neverwinter_nights_master import Command as BusinessCommand
from core.settings import runtime_options

ACTIONS = {
    "BMMA": "challenge",
    "BMCA": "availability",
    "BMCC": "create_account",
    "BMPA": "login",
    "BMAU": "authorize_keys",
    "BMST": "server_status",
    "BMSU": "update_server",
    "BMMO": "update_module",
    "BMHB": "heartbeat",
    "BMDC": "disconnect",
    "BMBA": "add_buddy",
    "BMBC": "remove_buddy",
    "BMBE": "list_buddies",
    "BMBI": "get_flag",
    "BMFG": "set_flag",
}


class Command(BusinessCommand):
    @property
    def tag(self):
        return next(key for key, value in ACTIONS.items() if value == self.action)


def _creation_key() -> RSA.RsaKey:
    path = runtime_options.get("UNISPY_NWMASTER_CREATION_KEY_FILE")
    if path:
        key = RSA.import_key(Path(path).read_bytes())
        if key.has_private() and key.size_in_bits() == 512 and key.e == 65537:
            return key
        raise ValueError("Invalid legacy NWMaster creation key")
    # RSA.generate enforces modern sizes. NWN requires exactly 16 limbs.
    exponent = 65537
    while True:
        p, q = getPrime(256), getPrime(256)
        n = p * q
        order = math.lcm(p - 1, q - 1)
        if p != q and n.bit_length() == 512 and math.gcd(order, exponent) == 1:
            return RSA.construct((n, exponent, pow(exponent, -1, order), p, q))


_key = lru_cache(maxsize=1)(_creation_key)


def _swap_words(data: bytes) -> bytes:
    # Most significant 32-bit limb first, each individual limb little-endian.
    return struct.pack("<16I", *struct.unpack(">16I", data))


def _proof(data: bytes) -> str | None:
    if len(data) != 64:
        return None
    cipher = int.from_bytes(_swap_words(data), "big")
    if cipher >= _key().n:
        return None
    # The wire format has its own padding. Use PyCryptodome's blinded raw
    # private operation, as used internally by its RSA padding implementations.
    message = _key()._decrypt_to_bytes(cipher)  # pyright: ignore[reportAttributeAccessIssue]
    limbs = struct.unpack(">16I", message)
    if limbs[0] or limbs[1] & ~0x7FFF != 0x08000000:
        return None
    if any(v > 0x7FFF for v in limbs[2:5] + limbs[13:]):
        return None
    if any(v > 0xFFFF for v in limbs[5:13]):
        return None
    return "".join(f"{v:04x}" for v in limbs[5:13])


MAX_PACKET = 65507


class Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def take(self, n: int) -> bytes:
        end = self.pos + n
        if end > len(self.data):
            raise ValueError("Truncated NWMaster packet")
        part = self.data[self.pos : end]
        self.pos = end
        return part

    def u16(self) -> int:
        return int.from_bytes(self.take(2), "little")

    def blob(self) -> bytes:
        return self.take(self.u16())

    def text(self, limit: int = 256, *, empty: bool = False) -> str:
        value = self.blob().decode(errors="replace")
        if "\0" in value or len(value.encode()) > limit or (not value and not empty):
            raise ValueError("Invalid NWMaster string")
        return value

    def count(self, min_size: int, maximum: int = 65535) -> range:
        n = self.u16()
        if n > maximum or n * min_size > len(self.data) - self.pos:
            raise ValueError("Invalid NWMaster list size")
        return range(n)

    def finish(self):
        if self.pos != len(self.data):
            raise ValueError("Unexpected extra NWMaster data")


def parse(packet: bytes) -> Command:
    if not 4 <= len(packet) <= MAX_PACKET:
        raise ValueError("Bad datagram")
    tag = packet[:4].decode("ascii")
    cmd = Command.model_validate({"action": ACTIONS.get(tag)})
    tag = cmd.tag
    r = Reader(packet[4:])
    if tag in {
        "BMMA",
        "BMCA",
        "BMCC",
        "BMPA",
        "BMAU",
        "BMST",
        "BMBA",
        "BMBC",
        "BMBE",
        "BMBI",
        "BMFG",
    }:
        cmd.port = r.u16()
    if tag == "BMMA" and r.pos < len(r.data):
        r.u16()
    elif tag == "BMPA":
        from frontends.verification import local, operations

        salt = r.blob()
        cmd.name = r.text()
        proof = r.blob()
        candidate = local.credential("nwn", cmd.name)
        if candidate and operations.nwn(candidate, salt, proof):
            cmd.digest = candidate
        r.take(4)
    elif tag == "BMCC":
        cmd.name = r.text()
        if r.pos < len(r.data):
            cmd.email = r.text(1024, empty=True)
        if r.pos < len(r.data):
            cmd.digest = _proof(r.blob())
        while r.pos < len(r.data):
            r.blob()
    elif tag in {"BMCA", "BMBA", "BMBC", "BMBE", "BMBI", "BMFG"}:
        cmd.name = r.text()
        if tag in {"BMBA", "BMBC"}:
            cmd.buddy = r.text()
            cmd.contact_cost = len(cmd.buddy.encode()) + 8
            cmd.contact_budget = MAX_PACKET - 8
        if tag == "BMFG":
            cmd.value = r.u16()
    elif tag == "BMAU":
        r.take(8)
        r.blob()
        for _ in r.count(4, maximum=64):
            cmd.keys.append(r.text())
            r.blob()
        cmd.name = r.text()
    elif tag == "BMSU":
        platform, game, build, gs, exp = struct.unpack("<BBH2xBxB", r.take(9))
        cmd.changes = {
            "platform": platform,
            "gametype": game,
            "build": build,
            "gamespy": gs,
            "expansion": exp,
        }
    elif tag == "BMMO":
        cmd.changes = {
            "expansion": r.take(1)[0],
            "modulename": r.text(1024, empty=True),
        }
    elif tag == "BMDC":
        r.u16()
        players = r.count(2)
        cmd.shutdown = not players
        for _ in players:
            cmd.keys.extend(r.text() for _ in r.count(2, maximum=64))
    r.finish()
    return cmd


def exchange(name, request: Request, send) -> Response:
    try:
        cmd = parse(request.body)
    except (ValueError, struct.error):
        return Response()
    if cmd.tag == "BMMA":
        import secrets
        import string

        salt = "".join(
            secrets.choice(string.ascii_letters + string.digits) for _ in range(8)
        ).encode()
        field = len(salt).to_bytes(2, "little") + salt
        return Response(body=b"BMDA" + (1).to_bytes(2, "little") + field + field)
    from .encoding import render

    reply = render(send(request.model_copy(update={"body": b""}), cmd), cmd, request)
    if cmd.tag == "BMCC" and cmd.digest and reply.body.startswith(b"BMCD"):
        from frontends.verification.local import remember

        if reply.body.endswith(b"\x00\x00"):
            remember("nwn", cmd.name, cmd.digest)
    if (
        cmd.tag == "BMCA"
        and reply.body.startswith(b"BMCB")
        and reply.body.endswith(bytes(2))
    ):
        public = _key().e.to_bytes(4, "little") + _swap_words(
            _key().n.to_bytes(64, "big")
        )
        reply.body += len(public).to_bytes(2, "little") + public
    return reply
