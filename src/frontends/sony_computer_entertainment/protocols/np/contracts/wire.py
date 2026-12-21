import struct
from ipaddress import IPv4Address

from core.contracts.gateway import Delivery, Request, Response
from core.contracts.sony_computer_entertainment import np_commands
from core.contracts.sony_computer_entertainment.np import Result

from .codec import string, ticket


def exchange(name: str, request: Request, switcher) -> Response:
    from .codec import (
        GREETING,
        HEADER,
        notification,
        packet,
    )

    seq = 0
    data = np_commands.Command(operation="")
    if request.method == "TCP":
        if len(request.body) < HEADER.size:
            return Response(close=True)
        kind, code, length, seq = HEADER.unpack_from(request.body)
        if kind != 0 or length != len(request.body):
            return Response(close=True)
        data.code = code
        payload = request.body[HEADER.size :]
        from .codec import names

        try:
            if code in (0, 2, 4, 5, 6, 7, 21):
                data.values = names(
                    payload, {0: 3, 2: 5}.get(code, 1), allow_last_empty=code == 0
                )
                if code == 21 and len(data.values[0].encode()) > 16:
                    raise ValueError("Name too long")
            elif code in (8, 9):
                if len(payload) < (9 if code == 8 else 11):
                    raise ValueError("Short discovery")
                data.communication_id = (
                    payload[:9].split(bytes(1), 1)[0].decode("ascii")
                )
                if code == 9:
                    data.target = int.from_bytes(payload[9:11], "little")
            elif code == 22:
                data.service, _, raw = payload.partition(bytes(1))
                if (
                    not data.service
                    or len(raw) < 4
                    or int.from_bytes(raw[:4], "little") != len(raw) - 4
                ):
                    raise ValueError("Invalid ticket")
                data.cookie = raw[4:]
        except ValueError:
            data.malformed = True
    elif request.method == "UDP":
        if len(request.body) == 9 and request.body[0] == 1:
            data.uid = int.from_bytes(request.body[1:], "little", signed=True)
    result = np_commands.Reply.model_validate(switcher.invoke(request, data))
    if request.method == "OPEN":
        result.body = GREETING
    if data.code is not None:
        try:
            result.body = (
                packet(1, data.code, seq, encode_result(data, result)) + result.body
            )
        except (ValueError, struct.error):
            return Response(
                close=True,
                body=packet(1, data.code, seq, bytes([Result.INVALID_INPUT])),
            )
    elif result.endpoint:
        ip, port = result.endpoint
        result.body = struct.pack(">xx4sH", IPv4Address(ip).packed, port)
    for event in result.events:
        body = notification(
            {"requested": 7, "accepted": 8, "removed": 9, "presence": 10}[
                event.command
            ],
            event.name,
            event.online,
        )
        if event.connection_id:
            result.deliveries.append(
                Delivery(connection_id=event.connection_id, body=body)
            )
        else:
            result.body += body
    return Response.model_validate(
        result.model_dump(include=set(Response.model_fields))
    )


def encode_result(data, result):
    if result.result_code:
        return bytes([result.result_code])
    body = bytearray(1)
    if result.ticket_owner:
        uid, name, serial = result.ticket_owner
        blob = ticket(uid, name, data.service, data.cookie, serial)
        body.extend(struct.pack("<I", len(blob)) + blob)
    elif result.endpoint:
        ip, port = result.endpoint
        body.extend(struct.pack("<4sH", IPv4Address(ip).packed, port))
    elif result.account:
        name, avatar, uid = result.account
        body.extend(string(name) + string(avatar) + struct.pack("<q", uid))
        for i, group in enumerate(result.contacts):
            body.extend(struct.pack("<I", len(group)))
            for contact, online in group:
                body.extend(string(contact))
                if i == 0:
                    body.append(online)
    elif data.code in (8, 9):
        kind = "H" if data.code == 8 else "I"
        body.extend(
            struct.pack(f"<{len(result.ids) + 1}{kind}", len(result.ids), *result.ids)
        )
    return bytes(body)
