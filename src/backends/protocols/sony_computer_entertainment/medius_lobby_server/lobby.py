from dataclasses import dataclass

"""Lobby channel directory, membership, player lists and chat."""


from sqlalchemy.orm import Session

from backends.protocols.sony_computer_entertainment.medius import Channel
from backends.services.chat.modes import ChannelPolicy
from backends.services.chat.service import Admission, ChatService, JoinDenied, Recipient
from core.contracts.sony_computer_entertainment.commands import Application, Reply
from core.contracts.sony_computer_entertainment.commands import Push as Delivery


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
) -> dict:

    rows = storage.select_mls_channels(db, {"app": channel.app_id}).all()
    return dict(
        rows=[
            dict(
                channelid=x.channelid,
                name=x.name,
                players=x.players,
                max_players=x.max_players,
            )
            for x in rows
        ]
    )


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


def join(db: Session, channel: Channel, payload: Application) -> dict:
    lobby = payload.target
    if channel.account_id is None:
        return dict(outcome="membership_required")
    result = ChatService.join_channel(
        LobbyMembership(db, lobby, channel.app_id, channel.account_id)
    )
    if isinstance(result, JoinDenied):
        outcome = "full" if result is JoinDenied.FULL else "membership_required"
        return dict(outcome=outcome)
    return dict(
        outcome="ok",
        world=lobby,
        session=channel.session_key,
        access=channel.access_key,
    )


def players(
    db: Session, channel: Channel, payload: Application, extended: bool
) -> dict:
    lobby = payload.target
    rows = storage.select_mls_channels_players(
        db, {"lobby": lobby, "app": channel.app_id}
    ).all()
    return dict(
        rows=[
            dict(username=x.username, accountid=x.accountid, name=x.name) for x in rows
        ]
    )


def chat(db: Session, channel: Channel, payload: Application) -> Reply:
    mode, target = payload.mode, payload.target
    sender = channel.account_id
    if sender is None or mode not in (0, 1):
        return Reply()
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
        return Reply()
    members = (Recipient(row.accountid, row.connection_id) for row in rows)
    destinations = (
        ChatService.whisper(target, members)
        if mode == 1
        else ChatService.broadcast(members, exclude=sender)
    )
    return Reply(
        details=dict(sender=sender, name=rows[0].username),
        deliveries=[Delivery(connection_id=cid) for cid in destinations],
    )
