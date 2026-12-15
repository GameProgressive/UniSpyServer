"""Lobby metadata and the Medius player and clan commands."""

import os
from struct import pack, unpack_from

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.sce.medius import Channel
from core.contracts.sce.medius import cstr, fixed
from core.contracts.sce.mls import header, reply


def clan(db: Session, channel: Channel, code: int, payload: bytes) -> bytes:
    args = {"app": channel.app_id, "account": channel.account_id}
    if code == 0x5401:
        app, name = unpack_from("<i32s", payload, 42)
        if app not in (0, channel.app_id) or not cstr(name):
            return reply(payload, 0x5501, -966, bytes(4))
        if db.scalar(
            text("SELECT 1 FROM sce.mls_clans WHERE leader_accountid=:account"), args
        ):
            return reply(payload, 0x5501, -992, bytes(4))
        clan_id = db.scalar(
            text("""
            INSERT INTO sce.mls_clans (app_id,name,leader_accountid)
            VALUES (:app,:name,:account) ON CONFLICT DO NOTHING RETURNING clan_id
        """),
            {**args, "name": cstr(name)},
        )
        return reply(payload, 0x5501, 0 if clan_id else -966, pack("<i", clan_id or 0))

    wanted = unpack_from("<i", payload, 26)[0] if code == 0xDA01 else None
    row = db.execute(
        text("""
        SELECT c.*,a.username,p.channel_id FROM sce.mls_clans c
        JOIN sce.mas_accounts a ON a.accountid=c.leader_accountid
        LEFT JOIN sce.mls_channel_players p ON p.accountid=c.leader_accountid
        WHERE c.app_id=:app AND c.leader_accountid=:account
    """),
        args,
    ).first()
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


def query(db: Session, channel: Channel, code: int, payload: bytes) -> list[bytes]:
    if code in (0x5401, 0x7C01, 0xDA01):
        return [clan(db, channel, code, payload)]
    if code == 0x3101:
        account = unpack_from("<i", payload, 40)[0]
        name = db.scalar(
            text("SELECT username FROM sce.mas_accounts WHERE accountid=:account"),
            {"account": account},
        )
        return [
            reply(
                payload,
                0x3201,
                0,
                pack("<32sIii256x", fixed(name or "", 32), channel.app_id, 2, 1),
            )
        ]
    if code == 0x8601:
        version = os.getenv(
            "UNISPY_MLS_SERVER_VERSION", "Medius Lobby Server Version 2.10.0009"
        )
        return [pack("<H", 0x8701) + payload[2:23] + fixed(version, 56)]
    if code == 0x8C01:
        location = os.getenv("UNISPY_MLS_LOCATION_NAME", "UniSpy")
        return [header(payload, 0x8D01) + pack("<i64sii", 1, fixed(location, 64), 0, 1)]
    if code == 0x4701 and len(payload) >= 46:
        path = os.getenv("UNISPY_MLS_POLICY_FILE")
        policy = b""
        if path:
            with open(path, "rb") as file:
                policy = file.read(65536)
        return [
            reply(
                payload,
                0x4801,
                0,
                pack("<256si", policy[i : i + 255], i + 255 >= len(policy)),
            )
            for i in range(0, max(1, len(policy)), 255)
        ]
    if code in (0x8E01, 0x9601, 0x1101, 0x0B04, 0x5001, 0x4E01):
        return [reply(payload, code + 0x100)]
    if code in _EMPTY:
        target, width = _EMPTY[code]
        return [reply(payload, target, 1, bytes(width) + pack("<i", 1))]
    if code == 0xD201:
        return [header(payload, 0xD301) + pack("<40xii", 1, 1)]
    if code == 0x0D04 and len(payload) >= 30:
        return [reply(payload, 0x0E04, 0, payload[26:30] + bytes(400))]
    if code == 0xF101 and len(payload) >= 30:
        return [reply(payload, 0xF201, 1, bytes(8))]
    if code == 0x1204 and len(payload) >= 50:
        return [reply(payload, 0x1304, 0, payload[26:50])]
    if code == 0x9801 and len(payload) >= 110:
        return [header(payload, 0x9901) + fixed(cstr(payload[46:110]), 64) + bytes(7)]
    return []
