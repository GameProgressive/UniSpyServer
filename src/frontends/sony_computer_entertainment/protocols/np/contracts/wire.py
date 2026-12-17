from core.contracts.gateway import Delivery, Request, Response
from core.contracts.sony_computer_entertainment import np_commands


def exchange(name: str, request: Request, switcher) -> Response:
    from core.contracts.sony_computer_entertainment.np import (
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
        from core.contracts.sony_computer_entertainment.np import names

        try:
            if code in (0, 2, 4, 5, 6, 7, 21):
                data.values = names(
                    payload, {0: 3, 2: 5}.get(code, 1), allow_last_empty=code == 0
                )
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
        result.body = packet(1, data.code, seq, result.payload) + result.body
    for event in result.events:
        body = notification(event.command, event.name, event.online)
        if event.connection_id:
            result.deliveries.append(
                Delivery(connection_id=event.connection_id, body=body)
            )
        else:
            result.body += body
    return Response.model_validate(result.model_dump(exclude={"payload", "events"}))
