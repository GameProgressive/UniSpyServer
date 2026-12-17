"""Map public wire messages to a closed set of typed command REST requests."""

from core.contracts.electronic_arts import fesl_commands, theater_commands
from core.contracts.electronic_arts.commands import Command
from core.contracts.electronic_arts.frames import Frame, decode, encode
from core.contracts.gateway import Delivery, Request, Response


def _encode(frame: Frame) -> bytes:
    return encode(frame.kind, frame.identifier, frame.fields)


def ea_command(packet: Request) -> Command:
    return Command(
        operation="",
        frame=decode(packet.body) if packet.method in ("TCP", "UDP") else None,
    )


def dispatch(name, packet, switcher):
    from core.contracts.electronic_arts.commands import Reply

    try:
        command = ea_command(packet)
    except ValueError:
        return Response(close=packet.method != "UDP")
    api = switcher.api
    if not api.identify(packet.method, packet.path, command):
        return Response()
    if (
        command.frame
        and api is theater_commands
        and len(command.frame.tid.encode()) > 128
    ):
        return Response(close=packet.method != "UDP")
    from frontends.electronic_arts.protocols.fesl.contracts import fesl

    credentials = None
    if (
        api is fesl_commands
        and command.frame
        and api.identify(packet.method, packet.path, command) == "Login"
    ):
        raw = command.frame
        pair = fesl.read(raw)
        fields = {"TXN": raw.get("TXN")}
        if any(k.lower() == "tid" for k in raw.fields):
            fields["TID"] = raw.tid
        if pair:
            fields.update(name=pair[0], password=pair[1])
            if raw.get("returnEncryptedInfo").strip().lower() not in ("", "0", "false"):
                credentials = pair
        command.frame = raw.model_copy(update={"fields": fields})
    result = Reply.model_validate(switcher.invoke(packet, command))
    if credentials and result.frames and result.frames[0].get("lkey"):
        encrypted = fesl.encrypt(*credentials)
        if encrypted:
            result.frames[0].fields["encryptedLoginInfo"] = encrypted
    return Response(
        body=b"".join(map(_encode, result.frames)),
        close=result.close,
        deliveries=[
            Delivery(connection_id=cid, body=_encode(frame))
            for cid, frame in result.notifications.items()
        ],
    )
