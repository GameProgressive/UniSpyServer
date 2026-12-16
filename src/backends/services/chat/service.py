"""Chat policy and delivery planning. Adapters supply scoped, live directory rows.

No database, socket or broker ownership: a caller's transaction and wire
format remain local to its protocol. A destination can be a single connection
or a frontend that performs the final fan-out.
"""

from collections.abc import Callable, Hashable, Iterable
from dataclasses import dataclass
from enum import Enum, auto
from typing import Protocol

from core.contracts.chat.enums import ChannelMemberMode, ChannelMemberRole, ChannelMode
from core.contracts.chat.modes import ModeChange

from .modes import ChannelPolicy, MemberPolicy


class JoinDenied(Enum):
    NOT_FOUND = auto()
    INVITE_REQUIRED = auto()
    BANNED = auto()
    FULL = auto()


@dataclass(frozen=True, slots=True)
class Recipient[Identity, Destination: Hashable]:
    member: Identity
    destination: Destination


@dataclass(frozen=True, slots=True)
class Admission:
    invite_only: bool = False
    invited: bool = False
    banned: bool = False
    capacity: int | None = None
    occupied: int = 0

    def denial(self) -> JoinDenied | None:
        if self.invite_only and not self.invited:
            return JoinDenied.INVITE_REQUIRED
        if self.banned:
            return JoinDenied.BANNED
        if self.capacity is not None and self.occupied >= self.capacity:
            return JoinDenied.FULL
        return None


class Membership[C, M](Protocol):
    """An adapter bound to one authenticated user, scope and database transaction."""

    def find(self) -> C | None: ...
    def rules(self, channel: C) -> Admission: ...
    def add(self, channel: C) -> M: ...


class ChatService:
    @staticmethod
    def admission(
        policy: ChannelPolicy,
        occupied: int,
        *,
        invited: bool = False,
        banned: bool = False,
    ) -> Admission:
        return Admission(
            capacity=policy.capacity,
            occupied=occupied,
            invite_only=ChannelMode.INVITE_ONLY in policy.modes,
            invited=invited,
            banned=banned,
        )

    @staticmethod
    def change_modes(
        actor: MemberPolicy,
        channel: ChannelPolicy,
        changes: list[ModeChange],
        lookup: Callable[[str], MemberPolicy],
    ) -> None:
        if not actor.can_manage:
            raise PermissionError("Operator role required")
        for change in changes:
            if (
                isinstance(change.mode, ChannelMode)
                or change.mode == ChannelMemberMode.BANNED
            ):
                channel.apply(change)
            else:
                if change.mode == ChannelMemberRole.OWNER:
                    raise PermissionError(
                        "Cannot transfer ownership with a mode change"
                    )
                lookup(str(change.value)).apply(change)

    @staticmethod
    def join_channel[C, M](
        store: Membership[C, M], *, create: Callable[[], C] | None = None
    ) -> tuple[C, M] | JoinDenied:
        channel = store.find()
        if channel is None:
            if create is None:
                return JoinDenied.NOT_FOUND
            channel = create()
        denied = store.rules(channel).denial()
        if denied is not None:
            return denied
        return channel, store.add(channel)

    @staticmethod
    def can_kick(
        *,
        channel: str | int,
        actor_channel: str | int,
        target_channel: str | int,
        operator: bool,
    ) -> bool:
        return operator and actor_channel == channel == target_channel

    @staticmethod
    def broadcast[I, D: Hashable](
        members: Iterable[Recipient[I, D]], *, exclude: I | None = None
    ) -> list[D]:
        # Exclude the sender before coalescing members on the same frontend.
        return list(
            dict.fromkeys(
                row.destination
                for row in members
                if exclude is None or row.member != exclude
            )
        )

    @staticmethod
    def whisper[I, D: Hashable](
        target: I, candidates: Iterable[Recipient[I, D]]
    ) -> list[D]:
        """Private messages never fall back to a channel, even on a lookup miss."""
        return list(
            dict.fromkeys(row.destination for row in candidates if row.member == target)
        )

    @staticmethod
    def contact_routes[I: Hashable](
        sender: I, contacts: Iterable[I], blocks: Iterable[tuple[I, I]]
    ) -> list[Recipient[I, I]]:
        """Use only contacts and block edges from the authenticated namespace."""
        denied: set[I] = set()
        for owner, target in blocks:
            if owner == sender:
                denied.add(target)
            elif target == sender:
                denied.add(owner)
        return [
            Recipient(peer, peer)
            for peer in dict.fromkeys(contacts)
            if peer not in denied
        ]
