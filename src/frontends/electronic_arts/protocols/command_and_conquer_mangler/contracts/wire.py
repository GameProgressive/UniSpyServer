from core.contracts.electronic_arts.packets import Observation
from core.contracts.gateway import Response


def checksum(payload: bytes) -> bytes:
    value = 0
    for byte in payload:
        value = (((value << 1) | (value >> 31)) + byte) & 0xFFFFFFFF
    return value.to_bytes(4, "big")


def exchange(name, request, call):
    clean = request.model_copy(update={"query": "", "body": b""})
    packet = bytearray(request.body)
    if (
        request.method != "UDP"
        or len(packet) != 20
        or packet[16] not in (12, 43)
        or checksum(request.body[4:]) != packet[:4]
    ):
        return Response()
    reply = call(clean, Observation(multiple=bool(packet[17])))
    from ipaddress import IPv4Address

    for delivery in reply.deliveries:
        packet[8:10] = request.client_port.to_bytes(2, "big")
        packet[12:16] = IPv4Address(delivery.host).packed
        packet[16] = 44
        packet[:4] = checksum(bytes(packet[4:]))
        delivery.body = bytes(packet)
    return reply
