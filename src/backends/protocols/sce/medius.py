"""Medius connection state shared across stateless gateway workers."""

import hashlib
import math
import os
import re
import secrets
import time
from collections.abc import Callable
from ipaddress import IPv4Address
from struct import pack, unpack_from

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Request, Response
from core.contracts.sce.medius import (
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


def token_hash(key: str) -> bytes:
    return hashlib.sha256(key.encode()).digest()


def authenticate(
    db: Session, app_id: int, session_key: str, access_key: str
) -> int | None:
    if not session_key or not access_key:
        return None
    return db.scalar(
        text("""SELECT accountid FROM sce.mas_sessions WHERE token_hash=:token
                AND app_id=:app AND session_key=:key AND expires_at>:now"""),
        {
            "token": token_hash(access_key),
            "app": app_id,
            "key": session_key,
            "now": int(time.time()),
        },
    )


def revoke(db: Session, access_key: str) -> None:
    db.execute(
        text("DELETE FROM sce.mas_sessions WHERE token_hash=:token"),
        {"token": token_hash(access_key)},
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
            with open(os.getenv("UNISPY_MAS_PS3_HELLO_FILE", ""), "rb") as f:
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
            n = int(os.getenv("UNISPY_MEDIUS_RSA_N", "0"))
            d = int(os.getenv("UNISPY_MEDIUS_RSA_D", "0"))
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

    def save(self, db: Session) -> None:
        db.execute(
            text("""INSERT INTO sce.medius_connections(service,connection_id,client_index,state)
                 VALUES(:service,:cid,:idx,:state) ON CONFLICT(service,connection_id)
                 DO UPDATE SET state=excluded.state,touched_at=now()"""),
            {
                "service": self.service,
                "cid": self.connection_id,
                "idx": self.client_index,
                "state": self.model_dump_json(),
            },
        )

    def drop(self, db: Session) -> None:
        db.execute(
            text(
                "DELETE FROM sce.medius_connections WHERE service=:service AND connection_id=:cid"
            ),
            {"service": self.service, "cid": self.connection_id},
        )


def load_by_id(db: Session, connection_id: str, service: str) -> Channel | None:
    state = db.scalar(
        text(
            "SELECT state FROM sce.medius_connections WHERE service=:service AND connection_id=:cid"
        ),
        {"service": service, "cid": connection_id},
    )
    return Channel.model_validate_json(state) if state else None


def load(db: Session, request: Request, service: str) -> Channel:
    if not request.connection_id:
        raise ValueError("Missing connection id")
    params = {"service": service, "cid": request.connection_id}
    state = db.scalar(
        text("""UPDATE sce.medius_connections SET touched_at=now()
            WHERE service=:service AND connection_id=:cid RETURNING state"""),
        params,
    )
    if state:
        ch = Channel.model_validate_json(state)
    else:
        # Allocate the first vacant index under a per-service lock. An index is
        # leased until CLOSE, or reclaimed after an abandoned socket times out.
        db.execute(
            text(
                "SELECT pg_advisory_xact_lock(hashtext('sce.medius'),hashtext(:service))"
            ),
            params,
        )
        db.execute(
            text("""DELETE FROM sce.medius_connections WHERE service=:service
                AND touched_at<now()-interval '30 minutes'"""),
            params,
        )
        idx = db.scalar(
            text("""WITH used AS (SELECT client_index AS n FROM sce.medius_connections WHERE service=:service)
                SELECT min(n+1) FROM (SELECT -1 AS n UNION ALL SELECT n FROM used) AS candidate
                WHERE n+1 NOT IN (SELECT n FROM used)"""),
            params,
        )
        if idx is None or idx > 65534:
            raise ValueError("Medius server full")
        ch = Channel(
            connection_id=request.connection_id, service=service, client_index=idx
        )
        ch.save(db)
    if not ch.established:
        ch.count = int(
            db.scalar(
                text(
                    "SELECT count(*) FROM sce.medius_connections WHERE service=:service"
                ),
                params,
            )
            or 1
        )
    return ch


def process(
    db: Session,
    request: Request,
    service: str,
    app: Callable[[Session, Channel, Request, bytes], list[bytes]],
) -> Response:
    if request.method == "CLOSE":
        Channel(service=service, connection_id=request.connection_id).drop(db)
        return Response()
    if request.method not in ("OPEN", "TCP"):
        return Response(status=405)
    ch = load(db, request, service)
    if request.method == "OPEN":
        return Response()
    try:
        output = ch.handshake(request)
        if output is None:
            tag, data, _ = parse(request.body)
            if tag in (1, 0x20):
                ch.drop(db)
                return Response(close=True)
            output = b""
            if tag == 5:
                output = frame(5, data)
            elif tag == 0x0B:
                _, msg = ch.decode(request.body)
                output = b"".join(ch.encode(0x0A, p) for p in app(db, ch, request, msg))
    except ValueError:
        ch.drop(db)
        return Response(close=True)
    ch.save(db)
    return Response(body=output)
