"""Owner-managed channel directory. Live membership remains a separate operation."""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Room:
    channel: str
    title: str
    encrypted_password: bytes | None = field(repr=False)


class RoomStore(Protocol):
    """One transaction, scoped to an authenticated owner by the protocol adapter."""

    def lock(self) -> None: ...
    def count(self) -> int: ...
    def owned(self, channel: str) -> Room | None: ...
    def title_taken(self, title: str, excluding: str) -> bool: ...
    def insert(self, title: str, secret: bytes | None) -> str: ...
    def update(self, channel: str, title: str, secret: bytes | None) -> None: ...
    def delete(self, channel: str) -> None: ...


class RoomLimit(Exception):
    pass


class NotOwner(Exception):
    pass


class TitleTaken(Exception):
    pass


class RoomDirectory:
    def __init__(self, store: RoomStore, *, limit: int):
        self.store = store
        self.limit = limit

    def get(self, channel: str) -> Room:
        room = self.store.owned(channel)
        if room is None:
            raise NotOwner
        return room

    def destroy(self, channel: str) -> None:
        room = self.get(channel)
        self.store.delete(room.channel)

    def save(
        self,
        title: str,
        encrypted_password: bytes | None,
        *,
        channel: str | None = None,
    ) -> str:
        # Serialize title uniqueness and the owner quota with the eventual write.
        self.store.lock()
        if channel is None:
            if self.store.count() >= self.limit:
                raise RoomLimit
        else:
            channel = self.get(channel).channel
        if self.store.title_taken(title, channel or ""):
            raise TitleTaken
        if channel is None:
            return self.store.insert(title, encrypted_password)
        self.store.update(channel, title, encrypted_password)
        return channel
