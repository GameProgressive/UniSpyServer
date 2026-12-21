from core.contracts.gateway import Delivery, Response
from ipaddress import IPv4Address, ip_address
import struct

MAX_PACKET = 65507


def word(n: int) -> bytes:
    return struct.pack("<H", n)


def field(value: str | bytes) -> bytes:
    data = value.encode() if isinstance(value, str) else value
    if len(data) > MAX_PACKET - 8:
        raise ValueError("Field cannot fit in one datagram")
    return word(len(data)) + data


def render(result, cmd, request):
    if result.outcome is None:
        return Response()
    tag = cmd.tag
    status = word({"ok": 0, "taken": 2, "failed": 1, "conflict": 0x82}[result.outcome])
    extra = []
    if tag == "BMPA":
        body = b"BMPR" + field(cmd.name) + status
        if result.outcome == "ok":
            extra.append(b"BMRB" + word(cmd.port) + field(result.version))
            if result.motd:
                extra.append(b"BMMB" + field(result.motd))
    elif tag in ("BMCA", "BMCC", "BMBA", "BMBC"):
        body = (
            {"BMCA": b"BMCB", "BMCC": b"BMCD", "BMBA": b"BMBB", "BMBC": b"BMBD"}[tag]
            + field(cmd.name)
            + status
        )
    elif tag == "BMAU":
        body = (
            b"BMAR"
            + word(len(result.keys))
            + b"".join(
                field(key.encode()[:8].ljust(8, b"\0")) + word(banned) + word(expansion)
                for key, banned, expansion in result.keys
            )
        )
    elif tag == "BMST":
        body = b"BMSR" + status
    elif tag == "BMFG":
        body = b"BMBH" + status
    elif tag == "BMBI":
        body = b"BMBJ" + status + word(result.flag)
    else:
        rows = bytearray()
        for name, host, port in result.buddies:
            addr = ip_address(host) if host else None
            ip = int(addr) if isinstance(addr, IPv4Address) else 0
            rows.extend(field(name) + ip.to_bytes(4, "little") + word(port))
            if len(rows) + 8 > MAX_PACKET:
                return Response(body=b"BMBF" + word(1) + word(0))
        body = b"BMBF" + status + word(len(result.buddies)) + rows
    return Response(
        body=body,
        deliveries=[
            Delivery(
                body=packet,
                host=request.client_ip,
                port=request.client_port,
                source_port=request.server_port,
            )
            for packet in extra
        ],
    )
