"""Map public wire messages to a closed set of typed command RPCs."""

from core.contracts.ea import fesl_commands, theater_commands
from core.contracts.gateway import Delivery, Request, Response
from core.contracts.listeners import ENDPOINTS
from core.contracts.routes import (
    EA_FESL,
    EA_THEATER,
    SCE_DME,
    SCE_MAS,
    SCE_MLS,
    SCE_MUIS,
    SCE_NP,
)
from core.contracts.sce import (
    dme_commands,
    mas_commands,
    mls_commands,
    muis_commands,
    np_commands,
)

SERVICES = {
    "mas": (SCE_MAS, mas_commands),
    "muis": (SCE_MUIS, muis_commands),
    "mls": (SCE_MLS, mls_commands),
    "dme": (SCE_DME, dme_commands),
    "np": (SCE_NP, np_commands),
    "fesl": (EA_FESL, fesl_commands),
    "theater": (EA_THEATER, theater_commands),
}


def invoke(name: str, packet: Request, command, send):
    prefix, api = SERVICES[ENDPOINTS[name].module]
    operation = api.identify(packet.method, packet.path, command)
    if operation is None:
        raise ValueError("Unknown command")
    if (ENDPOINTS[name].module in {"mas", "mls", "muis"} and command.tag == 11) or (
        ENDPOINTS[name].module == "dme" and command.tag not in (-1, 5)
    ):
        from .application import decode

        command = decode(command, operation)
    from .registry import service_type

    if ENDPOINTS[name].family == "ea":
        return service_type(name).protocol_client.invoke(
            operation, name, packet, command, send, prefix
        )
    data = api.REQUESTS[operation].model_validate(
        command.model_copy(update={"operation": operation}), from_attributes=True
    )
    envelope = packet.model_dump(mode="json", exclude={"body"})
    envelope.update(listener=name, data=data.model_dump(mode="json"))
    result = send(f"{prefix}/{operation}Handler", envelope)
    if result.pop("operation") != operation:
        raise ValueError("Unexpected command response")
    return result


from frontends.ea.library.frames import ea_command as ea_command


def dispatch(name: str, packet: Request, send, *, channels=None) -> Response:
    if ENDPOINTS[name].module in {"mas", "mls", "muis", "dme"}:
        from .medius import exchange

        return exchange(name, packet, send, channels)
    if name in {"NP", "NPUDP"}:
        return _np(name, packet, send)
    from frontends.ea.library.frames import dispatch as exchange_ea

    return exchange_ea(name, packet, send)


def _np(name: str, request: Request, send) -> Response:
    from core.contracts.sce.np import GREETING, HEADER, notification, packet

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
        from core.contracts.sce.np import names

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
    result = np_commands.Reply.model_validate(invoke(name, request, data, send))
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
