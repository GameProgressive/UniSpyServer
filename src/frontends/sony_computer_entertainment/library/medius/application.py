"""Decode Medius application fields only after channel decryption."""

import struct
from struct import unpack_from

from core.contracts.sony_computer_entertainment.commands import Application, Command
from frontends.sony_computer_entertainment.library.medius.text import cstr


def decode(command: Command, operation: str) -> Command:
    raw = command.payload
    item = Application(
        size=len(raw), code=command.code, message_id=raw[2:23], key=cstr(raw[23:40])
    )
    if command.tag != 11:
        item = Application(size=len(raw))
    try:
        match operation:
            case "AdmitServer" | "AdmitPlayer":
                if len(raw) in (106, 107):
                    item.world, item.app = unpack_from(
                        "<3xHI" if len(raw) == 107 else "<II", raw
                    )
                    item.key, item.access = cstr(raw[-34:-17]), cstr(raw[-17:])
            case "BindAddress":
                item.world, item.app, item.target = unpack_from("<3xHI6xH", raw)
            case "ReadyTcp" | "SetReceiveFlag":
                offset = int(operation == "ReadyTcp")
                mask = raw[offset] if len(raw) > offset else 0
                item.subscriptions = [
                    name
                    for bit, name in (
                        (1, "broadcast"),
                        (2, "multicast"),
                        (4, "unicast"),
                        (8, "membership"),
                    )
                    if mask & bit
                ]
            case "Broadcast" | "BroadcastDatagram":
                item.content = raw
            case "Unicast" | "UnicastDatagram":
                item.target = unpack_from("<H", raw)[0]
                item.destinations = [item.target] if item.target < 10 else []
                item.content = raw[2:]
            case "Multicast" | "MulticastDatagram":
                if not raw or len(raw) <= raw[0]:
                    item.malformed = True
                else:
                    end = raw[0] + 1
                    mask = int.from_bytes(raw[1:end], "little")
                    item.destinations = [
                        slot for slot in range(10) if mask & (1 << slot)
                    ]
                    item.content = raw[end:]
            case "StartGame":
                item.app = unpack_from("<i", raw, 30)[0]
            case "Login":
                item.name, item.password = cstr(raw[40:72]), cstr(raw[72:104])
            case "CreateAccount":
                item.app = unpack_from("<i", raw, 42)[0]
                item.name, item.password = cstr(raw[46:78]), cstr(raw[78:110])
            case "GetUniverseInformation":
                item.mask = unpack_from("<I", raw, 26)[0]
                item.include_news = bool(item.mask & 2)
                item.include_online = bool(item.mask & 64)
            case "CreateGame":
                (
                    item.app,
                    item.minimum,
                    item.maximum,
                    item.level,
                    name,
                    password,
                    _,
                    item.skill,
                    item.rules,
                    item.g1,
                    item.g2,
                    item.g3,
                    item.host,
                ) = unpack_from("<4i64s32s32s6i", raw, 42)
                item.name = cstr(name)
                item.game_password = password.split(bytes(1), 1)[0]
                if len(raw) >= 214:
                    item.attrs = unpack_from("<i", raw, 210)[0]
            case "JoinGame":
                item.world, _, password, _ = unpack_from("<ii32si", raw, 42)
                item.game_password = password.split(bytes(1), 1)[0]
            case "ReportGame":
                item.key = cstr(raw[2:19])
                item.world, item.count = unpack_from("<ii", raw, 22)
                item.status = {1: "open", 2: "active", 3: "closed"}.get(
                    unpack_from("<i", raw, 382)[0], ""
                )
            case "ListGames":
                item.page, item.limit = unpack_from("<HH", raw, 46)
            case "CreateClan":
                item.app, name = unpack_from("<i32s", raw, 42)
                item.name = cstr(name)
            case "GetClan" | "ListPlayersExtra":
                item.target = unpack_from("<i", raw, 26)[0]
            case "GetPlayer":
                item.target = unpack_from("<i", raw, 40)[0]
            case "JoinChannel":
                item.target, _ = unpack_from("<i32s", raw, 42)
            case "ListPlayers":
                item.target = unpack_from("<i", raw, 42)[0]
            case "Chat":
                item.mode, item.target, item.content = unpack_from("<ii64s", raw, 42)
            case "FilterText":
                item.name = cstr(raw[46:110])
            case "Directory0D04":
                item.content = raw[26:30]
            case "Directory1204":
                item.content = raw[26:50]
    except struct.error:
        item.malformed = True
    if operation in ("AdmitServer", "AdmitPlayer"):
        item.malformed |= len(raw) not in (106, 107)
        item.server_only = command.tag == 0 and len(raw) == 107
    return command.model_copy(update={"application": item, "payload": b""})
