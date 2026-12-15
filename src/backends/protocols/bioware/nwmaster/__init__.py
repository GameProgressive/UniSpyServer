"""Neverwinter Nights 1 and 2 BioWare master datagram service."""

from sqlalchemy.orm import Session

from core.contracts.gateway import Delivery, Request, Response

from .account import account
from .buddies import buddies
from .registry import registry
from .wire import MAX_PACKET, Reader


def handle(db: Session, request: Request) -> Response:
    if (
        request.method != "UDP"
        or not 4 <= len(request.body) <= MAX_PACKET
        or not request.client_port
    ):
        return Response()
    tag = request.body[:4]
    reader = Reader(request.body[4:])
    try:
        if tag in {b"BMMA", b"BMCA", b"BMCC", b"BMPA"}:
            packets = account(db, tag, reader)
        elif tag in {b"BMAU", b"BMST", b"BMSU", b"BMMO", b"BMHB", b"BMDC"}:
            return Response(body=registry(db, request, tag, reader))
        elif tag in {b"BMBA", b"BMBC", b"BMBE", b"BMBI", b"BMFG"}:
            return Response(body=buddies(db, tag, reader))
        else:
            # BMRA is an acknowledgment. Other server-to-client tags are ignored.
            return Response()
    except ValueError:
        return Response()

    return Response(
        body=packets[0],
        deliveries=[
            Delivery(
                body=packet,
                host=request.client_ip,
                port=request.client_port,
                source_port=request.server_port,
            )
            for packet in packets[1:]
        ],
    )
