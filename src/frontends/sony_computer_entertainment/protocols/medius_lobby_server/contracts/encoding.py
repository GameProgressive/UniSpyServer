from struct import pack
from types import SimpleNamespace

from core.contracts.sony_computer_entertainment.commands import Application
from frontends.sony_computer_entertainment.library.medius.fields import (
    header,
    net_info,
    reply,
)
from frontends.sony_computer_entertainment.library.medius.records import record
from frontends.sony_computer_entertainment.library.medius.text import fixed


def games(payload, extended, games, status):
    code, width = (0xEB01, 372) if extended else (0x2A01, 84)
    if not games:
        return [reply(payload, code, status, bytes(width - 4) + pack("<i", 1))]
    out = []
    for i, game in enumerate(games):
        last = i + 1 == len(games)
        name = fixed(game.name, 64)
        if extended:
            counts = [
                max(0, min(65535, n))
                for n in (game.player_count, game.min_players, game.max_players)
            ]
            data = pack(
                "<iHHH2x9i64s256xi",
                game.world_id,
                *counts,
                game.game_level,
                game.player_skill_level,
                game.rules_set,
                game.gen_field1,
                game.gen_field2,
                game.gen_field3,
                game.protected,
                {"open": 1, "active": 2, "closed": 3}[game.status],
                game.game_host_type,
                name,
                last,
            )
        else:
            data = pack(
                "<i64s4i",
                game.world_id,
                name,
                {"open": 1, "active": 2, "closed": 3}[game.status],
                game.game_host_type,
                game.player_count,
                last,
            )
        out.append(reply(payload, code, 0, data))
    return out


def channels(payload, extended, rows):
    code = 0xED01 if extended else 0x2C01
    if not rows:
        return [reply(payload, code, 1, bytes(96 if extended else 72) + pack("<i", 1))]
    out = []
    for i, row in enumerate(rows):
        last = i + 1 == len(rows)
        if extended:
            data = pack(
                "<iHH24x64si",
                row.channelid,
                min(65535, row.players),
                min(65535, row.max_players),
                fixed(row.name, 64),
                last,
            )
        else:
            data = pack(
                "<i64sii", row.channelid, fixed(row.name, 64), row.players, last
            )
        out.append(reply(payload, code, 0, data))
    return out


def players(payload, extended, rows):
    lobby = payload.target
    code = 0xDD01 if extended else 0x2E01
    out = []
    for i, row in enumerate(rows or [None]):
        last = i + 1 >= len(rows)
        name = fixed(row.username if row else "", 32)
        account = row.accountid if row else 0
        status = 2 if row else 0
        if extended:
            data = pack(
                "<i32siii64s64xi",
                account,
                name,
                status,
                lobby if row else 0,
                0,
                fixed(row.name if row else "", 64),
                last,
            )
        else:
            data = pack("<ii32s256xiB3x", status, account, name, 1, last)
        out.append(reply(payload, code, 0 if row else 1, data))
    return out


_EMPTY = {
    0xD601: (0xD701, 176),
    0x0F04: (0xF001, 440),
    0x6401: (0x6501, 248),
    0x7A01: (0x7B01, 244),
    0x7E01: (0x7F01, 208),
    0x4C01: (0x4D01, 1004),
}


def clan(payload, row, code):
    wanted = payload.target
    if code == 0x7C01:
        data = (
            pack(
                "<iI32si32s256xii",
                row.clan_id,
                row.app_id,
                fixed(row.name, 32),
                row.leader_accountid,
                fixed(row.username, 32),
                0,
                1,
            )
            if row
            else bytes(336) + pack("<i", 1)
        )
        return reply(payload, 0x7D01, 0 if row else 1, data)
    if not row or row.clan_id != wanted:
        return reply(payload, 0xDB01, 1, bytes(444) + pack("<i", 1))
    data = pack(
        "<i32s256xii144xi",
        row.leader_accountid,
        fixed(row.username, 32),
        2,
        row.channel_id or 0,
        1,
    )
    return reply(payload, 0xDB01, 0, data)


def policy_pages(payload, policy):
    return [
        reply(
            payload,
            18433,
            0,
            pack("<256si", policy[i : i + 255], i + 255 >= len(policy)),
        )
        for i in range(0, max(1, len(policy)), 255)
    ]


def empty_list(code: int, payload: Application) -> list[bytes]:
    target, width = _EMPTY[code]
    return [reply(payload, target, 1, bytes(width) + pack("<i", 1))]


def render(result, payload, op):
    r = SimpleNamespace(**result.details)
    if "outcome" in result.details:
        from frontends.sony_computer_entertainment.library.medius.outcomes import STATUS

        r.status = STATUS[r.outcome]
    rows = [SimpleNamespace(**row) for row in getattr(r, "rows", [])]
    extra = op.endswith("Extra")
    if op == "Chat":
        for event in result.deliveries:
            event.tag = 10
            event.body = header(payload, 0x3C01) + pack(
                "<i32si64s", r.sender, fixed(r.name, 32), payload.mode, payload.content
            )
        return
    if op.startswith("ListGames"):
        items = games(payload, extra, rows, r.status)
    elif op.startswith("ListChannels"):
        items = channels(payload, extra, rows)
    elif op.startswith("ListPlayers"):
        items = players(payload, extra, rows)
    elif op in ("CreateGame", "CreateClan"):
        items = [
            reply(
                payload,
                0x1E01 if op == "CreateGame" else 0x5501,
                r.status,
                pack("<i", r.id),
            )
        ]
    elif op in ("JoinChannel", "JoinGame"):
        game = op == "JoinGame"
        info = (
            bytes(156)
            if r.status
            else net_info("MLS", r.world, r.session, r.access, game=game)
        )
        items = [
            reply(
                payload,
                0x2401 if game else 0x2601,
                r.status,
                (pack("<i", 0 if r.status else 4) if game else b"") + info,
            )
        ]
    elif op in ("GetClan", "GetMyClan"):
        items = [
            clan(
                payload,
                rows[0] if rows else None,
                0x7C01 if op == "GetMyClan" else 0xDA01,
            )
        ]
    elif op == "GetPlayer":
        items = [
            reply(
                payload, 12801, 0, pack("<32sIii256x", fixed(r.name, 32), r.app, 2, 1)
            )
        ]
    elif op == "ServerVersion":
        items = [pack("<H", 34561) + payload.message_id + fixed(r.version, 56)]
    elif op == "Locations":
        items = [
            header(payload, 36097) + pack("<i64sii", 1, fixed(r.location, 64), 0, 1)
        ]
    elif op == "GetPolicy":
        items = policy_pages(payload, result.body)
        result.body = b""
    elif op == "FilterText":
        items = (
            [header(payload, 39169) + fixed(payload.name, 64) + bytes(7)]
            if payload.size >= 110
            else []
        )
    elif payload.code in _EMPTY:
        items = empty_list(payload.code, payload)
    elif op == "DirectoryD201":
        items = [header(payload, 54017) + pack("<40xii", 1, 1)]
    elif op == "Directory0D04":
        items = (
            [reply(payload, 3588, 0, payload.content + bytes(400))]
            if payload.size >= 30
            else []
        )
    elif op == "DirectoryF101":
        items = [reply(payload, 61953, 1, bytes(8))] if payload.size >= 30 else []
    elif op == "Directory1204":
        items = [reply(payload, 4868, 0, payload.content)] if payload.size >= 50 else []
    else:
        code = {
            "EndSession": 1537,
            "Logout": 5633,
            "Directory8E01": 0x8F01,
            "Directory9601": 0x9701,
            "Directory1101": 0x1201,
            "Directory0B04": 0x0C04,
            "Directory5001": 0x5101,
            "Directory4E01": 0x4F01,
        }[op]
        items = [reply(payload, code)]
    result.records = [record(10, item) for item in items]
