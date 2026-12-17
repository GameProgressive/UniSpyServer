from dataclasses import dataclass

"""Lobby channel directory, membership, player lists and chat."""

from struct import pack

from sqlalchemy.orm import Session

from backends.protocols.sony_computer_entertainment.medius import Channel
from backends.services.chat.modes import ChannelPolicy
from backends.services.chat.service import Admission, ChatService, JoinDenied, Recipient
from core.contracts.sony_computer_entertainment.commands import Application
from core.contracts.sony_computer_entertainment.commands import Push as Delivery
from core.contracts.sony_computer_entertainment.medius import fixed
from core.contracts.sony_computer_entertainment.medius_lobby_server import (
    header,
    net_info,
    reply,
)
from core.settings import runtime_options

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


@dataclass(frozen=True)
class Lobby:
    id: int
    capacity: int


@dataclass
class LobbyMembership:
    db: Session
    lobby_id: int
    app_id: int
    account_id: int

    def find(self) -> Lobby | None:
        # Lock the lobby until admission and upsert complete in the same transaction.
        capacity = storage.select_mls_channels_join(
            self.db, {"lobby": self.lobby_id, "app": self.app_id}
        )
        return Lobby(self.lobby_id, capacity) if capacity is not None else None

    def rules(self, channel: Lobby) -> Admission:
        occupied = storage.select_mls_channel_players(
            self.db, {"lobby": channel.id, "account": self.account_id}
        )
        return ChatService.admission(
            ChannelPolicy([], None, channel.capacity, []), occupied
        )

    def add(self, channel: Lobby) -> None:
        storage.insert_mls_channel_players(
            self.db, {"lobby": channel.id, "account": self.account_id}
        )


def join(db: Session, channel: Channel, payload: Application) -> bytes:
    lobby = payload.target
    if channel.account_id is None:
        return reply(payload, 0x2601, -976, bytes(156))
    result = ChatService.join_channel(
        LobbyMembership(db, lobby, channel.app_id, channel.account_id)
    )
    if isinstance(result, JoinDenied):
        status = -948 if result is JoinDenied.FULL else -976
        return reply(payload, 0x2601, status, bytes(156))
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
    sender = channel.account_id
    if sender is None or mode not in (0, 1):
        return []
    rows = storage.select_mls_connections_chat(
        db,
        {
            "sender": sender,
            "source": channel.connection_id,
            "app": channel.app_id,
            "target": target,
            "direct": mode == 1,
        },
    ).all()
    if not rows:
        return []
    members = (Recipient(row.accountid, row.connection_id) for row in rows)
    destinations = (
        ChatService.whisper(target, members)
        if mode == 1
        else ChatService.broadcast(members, exclude=sender)
    )
    body = header(payload, 0x3C01) + pack(
        "<i32si64s", sender, fixed(rows[0].username, 32), mode, message
    )
    return [Delivery(connection_id=cid, tag=10, body=body) for cid in destinations]
