"""Lobby channel directory, membership, player lists and chat."""

from core.settings import runtime_options
from struct import pack

from sqlalchemy.orm import Session

from backends.protocols.sce.medius import Channel, load_by_id
from core.contracts.sce.commands import Application
from core.contracts.sce.commands import Push as Delivery
from core.contracts.sce.medius import fixed
from core.contracts.sce.mls import header, net_info, reply

from . import data as storage


def seed(db: Session, app: int):
    for item in runtime_options.get("UNISPY_MLS_CHANNELS", "Aquatos:256").split(","):
        name, sep, capacity = item.partition(":")
        if name.strip() and sep:
            size = int(capacity.strip()) if capacity.strip().isdigit() else 256
            storage.insert_mls_channels(
                db, {"app": app, "name": name.strip(), "size": min(4096, max(1, size))}
            )


def listing(
    db: Session, channel: Channel, payload: Application, extended: bool
) -> list[bytes]:
    code = 0xED01 if extended else 0x2C01
    rows = storage.select_mls_channels(db, {"app": channel.app_id}).all()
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


def join(db: Session, channel: Channel, payload: Application) -> bytes:
    lobby = payload.target
    args = {"lobby": lobby, "app": channel.app_id, "account": channel.account_id}
    capacity = storage.select_mls_channels_join(db, args)
    if capacity is None:
        return reply(payload, 0x2601, -976, bytes(156))
    count = storage.select_mls_channel_players(db, args)
    if count >= capacity:
        return reply(payload, 0x2601, -948, bytes(156))
    storage.insert_mls_channel_players(db, args)
    return reply(
        payload,
        0x2601,
        0,
        net_info("MLS", lobby, channel.session_key, channel.access_key),
    )


def players(
    db: Session, channel: Channel, payload: Application, extended: bool
) -> list[bytes]:
    lobby = payload.target
    rows = storage.select_mls_channels_players(
        db, {"lobby": lobby, "app": channel.app_id}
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


def chat(db: Session, channel: Channel, payload: Application) -> list[Delivery]:
    mode, target, message = payload.mode, payload.target, payload.content
    if mode not in (0, 1):
        return []
    recipients = storage.select_mls_connections_chat(
        db,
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
            out.append(Delivery(connection_id=row.connection_id, tag=10, body=data))
    return out
