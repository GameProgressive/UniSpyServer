"""C&C NAT address observation using a single fixed-width request."""

from ipaddress import IPv4Address

from sqlalchemy.orm import Session

from core.contracts.gateway import Delivery, Request, Response


def checksum(payload: bytes) -> bytes:
    value = 0
    for byte in payload:
        value = (((value << 1) | (value >> 31)) + byte) & 0xFFFFFFFF
    return value.to_bytes(4, "big")


def handle(db: Session, request: Request) -> Response:
    packet = bytearray(request.body)
    if (
        request.method != "UDP"
        or len(packet) != 20
        or packet[16] not in (12, 43)
        or checksum(request.body[4:]) != packet[:4]
        or not 1 <= request.server_port <= 65532
        or not 1 <= request.client_port <= 65535
    ):
        return Response()
    try:
        peer = IPv4Address(request.client_ip)
    except ValueError:
        return Response()
    if peer.is_unspecified or peer.is_multicast or int(peer) == 0xFFFFFFFF:
        return Response()
    # Respond only to the observed source. The packet's embedded address is opaque.
    packet[8:10] = request.client_port.to_bytes(2, "big")
    packet[12:16] = peer.packed
    packet[16] = 44
    packet[:4] = checksum(bytes(packet[4:]))
    body = bytes(packet)
    return Response(
        deliveries=[
            Delivery(
                body=body,
                host=str(peer),
                port=request.client_port + i,
                source_port=request.server_port + i,
            )
            for i in range(4 if packet[17] else 1)
            if request.client_port + i <= 65535
        ]
    )
