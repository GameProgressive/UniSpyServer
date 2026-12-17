"""Local suffix overrides and bounded forwarding for the player DNS stub."""

import json
import socket
from ipaddress import IPv4Address
from pathlib import Path
from uuid import UUID

from dnslib import CLASS, QTYPE, RCODE, RR, A, DNSError, DNSRecord
from pydantic import BaseModel, ConfigDict, Field, model_validator

from core import CONFIG_DIR
from core.settings import unique_fields


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    enabled: bool
    listening_address: IPv4Address
    listening_port: int = Field(ge=0, le=65535)
    udp_server_id: UUID
    tcp_server_id: UUID
    target_address: IPv4Address
    ttl: int = Field(ge=0, le=2147483647)
    upstream: tuple[IPv4Address, ...]
    domains: dict[str, tuple[str, ...]]

    @model_validator(mode="after")
    def validate_local(self):
        if not self.listening_address.is_loopback:
            raise ValueError("DNS must listen on IPv4 loopback")
        if self.udp_server_id == self.tcp_server_id:
            raise ValueError("DNS listener IDs must differ")
        if self.listening_port == 53 and self.listening_address in self.upstream:
            raise ValueError("DNS cannot forward to itself")
        for group in self.domains.values():
            for name in group:
                labels = name.removesuffix(".").split(".")
                if (
                    len(labels) < 2
                    or len(name) > 254
                    or any(
                        not 1 <= len(part) <= 63
                        or not part.isascii()
                        or not part.replace("-", "").isalnum()
                        for part in labels
                    )
                ):
                    raise ValueError(f"Invalid DNS suffix: {name}")
        return self


def load(path: Path | None = None) -> Settings | None:
    path = path or CONFIG_DIR.parent / "dns" / "dns.json"
    if not path.exists():
        return None
    return Settings.model_validate(
        json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    )


def exchange(packet: bytes, address: str, tcp: bool, port: int = 53) -> bytes:
    # Connect UDP as well so only the configured peer can answer. Preserve EDNS
    # and unknown record types by forwarding the original wire bytes.
    with socket.socket(
        socket.AF_INET, socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM
    ) as sock:
        sock.settimeout(2)
        sock.connect((address, port))
        if not tcp:
            sock.send(packet)
            return sock.recv(65535)
        sock.sendall(len(packet).to_bytes(2, "big") + packet)
        with sock.makefile("rb") as stream:
            prefix = stream.read(2)
            size = int.from_bytes(prefix, "big")
            response = stream.read(size)
            if len(prefix) != 2 or len(response) != size:
                raise OSError("Incomplete upstream DNS frame")
            return response


class Resolver:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.roots = {
            tuple(name.lower().rstrip(".").encode("ascii").split(b"."))
            for group in settings.domains.values()
            for name in group
        }

    def resolve(self, packet: bytes, tcp: bool) -> bytes | None:
        try:
            request = DNSRecord.parse(packet)
        except DNSError:
            return None
        if request.header.qr:
            return None
        reply = request.reply(aa=0, ra=1)
        reply.header.ad = 0
        reply.header.rcode = RCODE.NOERROR
        if len(request.questions) != 1:
            reply.header.rcode = RCODE.FORMERR
        elif request.header.opcode:
            reply.header.rcode = RCODE.NOTIMP
        else:
            q = request.q
            labels = tuple(part.lower() for part in q.qname.label)
            if any(labels[i:] in self.roots for i in range(len(labels))):
                if q.qclass == CLASS.IN and q.qtype in (QTYPE.A, QTYPE.ANY):
                    reply.add_answer(
                        RR(
                            q.qname,
                            QTYPE.A,
                            ttl=self.settings.ttl,
                            rdata=A(str(self.settings.target_address)),
                        )
                    )
            else:
                for upstream in self.settings.upstream:
                    try:
                        data = exchange(packet, str(upstream), tcp)
                        result = DNSRecord.parse(data)
                    except (OSError, DNSError):
                        continue
                    if (
                        result.header.qr
                        and result.header.id == request.header.id
                        and result.questions == request.questions
                        and result.header.rcode != RCODE.SERVFAIL
                    ):
                        return data
                reply.header.rcode = RCODE.SERVFAIL
        return bytes(reply.pack())
