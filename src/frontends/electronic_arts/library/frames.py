"""Map public wire messages to a closed set of typed command REST requests."""

from collections.abc import Mapping

from core.contracts.electronic_arts import fesl_commands, theater_commands
from core.contracts.electronic_arts.commands import Command
from core.contracts.gateway import Delivery, Request, Response
from frontends.electronic_arts.library.codec import Frame, decode, encode


def _encode(frame: Frame) -> bytes:
    return encode(frame.kind, frame.identifier, frame.fields)


def ea_command(packet: Request) -> Command:
    return Command(
        operation="",
        frame=decode(packet.body) if packet.method in ("TCP", "UDP") else None,
    )


def check_theater_fields(fields):
    if (
        sum(len(k.encode()) + len(str(v).encode()) + 2 for k, v in fields.items())
        > 8192
    ):
        raise ValueError("Theater field limit exceeded")


def dispatch(name, packet, switcher):
    from core.contracts.electronic_arts.commands import Reply

    try:
        command = ea_command(packet)
    except ValueError:
        return Response(close=packet.method != "UDP")
    api = switcher.api
    if not switcher.identify(packet.method, packet.path, command):
        return Response()
    if (
        command.frame
        and api is theater_commands
        and len(command.frame.tid.encode()) > 128
    ):
        return Response(close=packet.method != "UDP")
    from frontends.electronic_arts.protocols.fesl.contracts import fesl

    if api is theater_commands and command.frame:
        tid = command.frame.tid
        command.frame.fields = _fields(command.frame)
        command.frame.fields["TID"] = tid
        check_theater_fields(command.frame.fields)
    credentials = None
    if (
        api is fesl_commands
        and command.frame
        and switcher.identify(packet.method, packet.path, command) == "Login"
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
    if api is fesl_commands and command.frame:
        names = {
            k.lower(): k
            for k in (
                "TXN",
                "TID",
                "name",
                "password",
                "subAccount",
                "entitlementTag",
                "groupName",
                "productCatalog",
                "productId",
                "status",
            )
        }
        command.frame.fields = {
            names.get(k.lower(), k): v for k, v in command.frame.fields.items()
        }
    result = Reply.model_validate(switcher.invoke(packet, command))
    if api is theater_commands and command.frame:
        from frontends.electronic_arts.protocols.theater.contracts.render import render

        if result.game:
            check_theater_fields({**result.game["fields"], "GID": result.game["gid"]})
        if result.player:
            check_theater_fields(result.player)
        if result.values:
            check_theater_fields(result.values)
        result = render(command.frame, result)
    if credentials and result.frames and result.frames[0].fields.get("lkey"):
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


_KEYS = {
    name.lower(): name
    for name in (
        "PROT",
        "GID",
        "LID",
        "UGID",
        "IP",
        "PORT",
        "EKEY",
        "SECRET",
        "JOIN",
        "MAX-PLAYERS",
        "AP",
        "QUEUE-LENGTH",
        "PID",
        "UID",
        "R-UID",
        "R-U-accid",
        "CID",
        "NAME",
        "TICKET",
        "PTYPE",
        "PL",
        "R-USER",
        "R-INT-IP",
        "R-INT-PORT",
        "INT-IP",
        "INT-PORT",
    )
}


def _fields(frame: Frame) -> dict[str, str]:
    # Preserve spelling of game-specific extension keys.
    return {
        _KEYS.get(key.lower(), key): (
            val[1:-1]
            if len(val) >= 2 and val.startswith('"') and val.endswith('"')
            else val
        )
        for key, val in frame.fields.items()
        if key.lower() != "tid"
    }


def message(kind: str, identifier: int, fields: Mapping[str, object]) -> Frame:
    return Frame(
        kind=kind, identifier=identifier, fields={k: str(v) for k, v in fields.items()}
    )
