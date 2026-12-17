"""Lobby metadata and the Medius player and clan commands."""

from core.settings import runtime_options
from struct import pack

from sqlalchemy.orm import Session

from backends.protocols.sony_computer_entertainment.medius import Channel
from core.contracts.sony_computer_entertainment.commands import Application
from core.contracts.sony_computer_entertainment.medius import fixed
from core.contracts.sony_computer_entertainment.medius_lobby_server import header, reply

from . import data as storage


def clan(db: Session, channel: Channel, code: int, payload: Application) -> bytes:
    args = {"app": channel.app_id, "account": channel.account_id}
    if code == 0x5401:
        app, name = payload.app, payload.name
        if app not in (0, channel.app_id) or not name:
            return reply(payload, 0x5501, -966, bytes(4))
        if storage.select_mls_clans(db, args):
            return reply(payload, 0x5501, -992, bytes(4))
        clan_id = storage.insert_mls_clans(db, {**args, "name": name})
        return reply(payload, 0x5501, 0 if clan_id else -966, pack("<i", clan_id or 0))

    wanted = payload.target if code == 0xDA01 else None
    row = storage.select_mls_clans_clan(db, args).first()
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


# Empty list terminators are protocol results. The reference MLS has no buddy,
# invitation, clan message or ranking data to publish for these queries.
_EMPTY = {
    0xD601: (0xD701, 176),
    0x0F04: (0xF001, 440),
    0x6401: (0x6501, 248),
    0x7A01: (0x7B01, 244),
    0x7E01: (0x7F01, 208),
    0x4C01: (0x4D01, 1004),
}


def player(db: Session, channel: Channel, payload: Application) -> list[bytes]:
    account = payload.target
    name = storage.select_mas_accounts_query(db, {"account": account})
    return [
        reply(
            payload,
            12801,
            0,
            pack("<32sIii256x", fixed(name or "", 32), channel.app_id, 2, 1),
        )
    ]


def version(db: Session, channel: Channel, payload: Application) -> list[bytes]:
    version = runtime_options.get(
        "UNISPY_MLS_SERVER_VERSION", "Medius Lobby Server Version 2.10.0009"
    )
    return [pack("<H", 34561) + payload.message_id + fixed(version, 56)]


def locations(db: Session, channel: Channel, payload: Application) -> list[bytes]:
    location = runtime_options.get("UNISPY_MLS_LOCATION_NAME", "UniSpy")
    return [header(payload, 36097) + pack("<i64sii", 1, fixed(location, 64), 0, 1)]


def policy(db: Session, channel: Channel, payload: Application) -> list[bytes]:
    if payload.size < 46:
        return []
    path = runtime_options.get("UNISPY_MLS_POLICY_FILE")
    policy = b""
    if path:
        with open(path, "rb") as file:
            policy = file.read(65536)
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
