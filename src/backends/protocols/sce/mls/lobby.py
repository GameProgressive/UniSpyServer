"""Lobby channel directory, membership, player lists and chat."""

import os
from struct import pack, unpack_from

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.sce.medius import Channel, load_by_id
from core.contracts.gateway import Delivery
from core.contracts.sce.medius import fixed
from core.contracts.sce.mls import header, net_info, reply


def seed(db: Session, app: int):
    for item in os.getenv("UNISPY_MLS_CHANNELS", "Aquatos:256").split(","):
        name, sep, capacity = item.partition(":")
        if name.strip() and sep:
            size = int(capacity.strip()) if capacity.strip().isdigit() else 256
            db.execute(
                text("""
                INSERT INTO sce.mls_channels(app_id,name,max_players) VALUES (:app,:name,:size)
                ON CONFLICT (app_id,name) DO NOTHING
            """),
                {"app": app, "name": name.strip(), "size": min(4096, max(1, size))},
            )


def listing(
    db: Session, channel: Channel, payload: bytes, extended: bool
) -> list[bytes]:
    code = 0xED01 if extended else 0x2C01
    rows = db.execute(
        text("""
        SELECT channelid,name,max_players,count(accountid) AS players
        FROM sce.mls_channels LEFT JOIN sce.mls_channel_players ON channel_id=channelid
        WHERE app_id=:app GROUP BY channelid ORDER BY channelid LIMIT 256
    """),
        {"app": channel.app_id},
    ).all()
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


def join(db: Session, channel: Channel, payload: bytes) -> bytes:
    lobby, _ = unpack_from("<i32s", payload, 42)
    args = {"lobby": lobby, "app": channel.app_id, "account": channel.account_id}
    capacity = db.scalar(
        text(
            "SELECT max_players FROM sce.mls_channels WHERE channelid=:lobby AND app_id=:app FOR UPDATE"
        ),
        args,
    )
    if capacity is None:
        return reply(payload, 0x2601, -976, bytes(156))
    count = db.scalar(
        text(
            "SELECT count(*) FROM sce.mls_channel_players WHERE channel_id=:lobby AND accountid<>:account"
        ),
        args,
    )
    if count >= capacity:
        return reply(payload, 0x2601, -948, bytes(156))
    db.execute(
        text("""
        INSERT INTO sce.mls_channel_players(channel_id,accountid) VALUES (:lobby,:account)
        ON CONFLICT(accountid) DO UPDATE SET channel_id=excluded.channel_id,joined_at=excluded.joined_at
    """),
        args,
    )
    return reply(
        payload,
        0x2601,
        0,
        net_info("MLS", lobby, channel.session_key, channel.access_key),
    )


def players(
    db: Session, channel: Channel, payload: bytes, extended: bool
) -> list[bytes]:
    lobby = unpack_from("<i", payload, 26 if extended else 42)[0]
    rows = db.execute(
        text("""
        SELECT c.name,a.accountid,a.username FROM sce.mls_channels c
        JOIN sce.mls_channel_players p ON p.channel_id=c.channelid
        JOIN sce.mas_accounts a ON a.accountid=p.accountid
        WHERE c.channelid=:lobby AND c.app_id=:app ORDER BY p.joined_at,p.accountid LIMIT 4096
    """),
        {"lobby": lobby, "app": channel.app_id},
    ).all()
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


def chat(db: Session, channel: Channel, payload: bytes) -> list[Delivery]:
    mode, target, message = unpack_from("<ii64s", payload, 42)
    if mode not in (0, 1):
        return []
    recipients = db.execute(
        text("""
        SELECT c.connection_id,a.username FROM sce.mls_connections c
        JOIN sce.mas_accounts a ON a.accountid=:sender
        LEFT JOIN sce.mls_channel_players p ON c.accountid=p.accountid
        WHERE c.app_id=:app AND (
            (:mode=1 AND c.accountid=:target) OR
            (:mode=0 AND c.accountid<>:sender AND p.channel_id=(
                 SELECT channel_id FROM sce.mls_channel_players WHERE accountid=:sender)))
        LIMIT 4096
    """),
        {
            "sender": channel.account_id,
            "app": channel.app_id,
            "target": target,
            "mode": mode,
        },
    )
    out = []
    for row in recipients:
        peer = load_by_id(db, row.connection_id, "mls")
        if peer:
            data = header(payload, 0x3C01) + pack(
                "<i32si64s", channel.account_id, fixed(row.username, 32), mode, message
            )
            out.append(
                Delivery(connection_id=row.connection_id, body=peer.encode(10, data))
            )
    return out
