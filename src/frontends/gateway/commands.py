"""Map public wire messages to a closed set of typed command RPCs."""

from core.contracts.ea import fesl_commands, theater_commands
from core.contracts.ea.commands import Command
from core.contracts.ea.frames import Frame, decode, encode
from core.contracts.gateway import Delivery, Request, Response
from core.contracts.listeners import ENDPOINTS
from core.contracts.routes import EA_FESL, EA_THEATER

SERVICES = {
    "fesl": (EA_FESL, fesl_commands),
    "theater": (EA_THEATER, theater_commands),
}


def invoke(name: str, packet: Request, command, send):
    prefix, api = SERVICES[ENDPOINTS[name].module]
    operation = api.identify(packet.method, packet.path, command)
    if operation is None:
        raise ValueError("Unknown command")
    data = api.REQUESTS[operation].model_validate(
        command.model_copy(update={"operation": operation}), from_attributes=True
    )
    envelope = packet.model_dump(mode="json", exclude={"body"})
    envelope.update(listener=name, data=data.model_dump(mode="json"))
    result = send(f"{prefix}/{operation}Handler", envelope)
    if result.pop("operation") != operation:
        raise ValueError("Unexpected command response")
    return result


def _encode(frame: Frame) -> bytes:
    return encode(frame.kind, frame.identifier, frame.fields)


def ea_command(packet: Request) -> Command:
    return Command(
        operation="",
        frame=decode(packet.body) if packet.method in ("TCP", "UDP") else None,
    )


def dispatch(name: str, packet: Request, send) -> Response:
    from core.contracts.ea.commands import Reply

    try:
        command = ea_command(packet)
    except ValueError:
        return Response(close=packet.method != "UDP")
    _, api = SERVICES[ENDPOINTS[name].module]
    if not api.identify(packet.method, packet.path, command):
        return Response()
    if (
        command.frame
        and api is theater_commands
        and len(command.frame.tid.encode()) > 128
    ):
        return Response(close=packet.method != "UDP")
    result = Reply.model_validate(invoke(name, packet, command, send))
    return Response(
        body=b"".join(map(_encode, result.frames)),
        close=result.close,
        deliveries=[
            Delivery(connection_id=cid, body=_encode(frame))
            for cid, frame in result.notifications.items()
        ],
    )
