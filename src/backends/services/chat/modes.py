"""Policy mutations over protocol-neutral state. The adapter owns persistence."""

from dataclasses import dataclass

from core.contracts.chat.enums import (
    ChannelMemberMode,
    ChannelMemberRole,
    ChannelMode,
    ModeOperation,
)
from core.contracts.chat.modes import ModeChange


def toggle(values: list[str], value: str, enabled: bool) -> list[str]:
    if enabled:
        return values if value in values else [*values, value]
    return [item for item in values if item != value]


@dataclass
class ChannelPolicy:
    modes: list[str]
    password: str | None
    capacity: int | None
    bans: list[str]
    grant_envelope: str | None = None

    @property
    def enabled(self) -> list[ChannelMode]:
        # Keep unknown extensions in storage but do not advertise them.
        result = [
            ChannelMode(m)
            for m in self.modes
            if m in ChannelMode
            and m not in (ChannelMode.PASSWORD_PROTECTED, ChannelMode.USER_LIMIT)
        ]
        if self.password:
            result.append(ChannelMode.PASSWORD_PROTECTED)
        if self.capacity:
            result.append(ChannelMode.USER_LIMIT)
        return result

    def apply(self, change: ModeChange):
        add = change.operation == ModeOperation.ADD
        if change.mode == ChannelMode.PASSWORD_PROTECTED:
            self.password = str(change.value) if add else None
            self.grant_envelope = change.grant_envelope if add else None
        elif change.mode == ChannelMode.USER_LIMIT:
            self.capacity = (
                int(change.value) if add and isinstance(change.value, int) else None
            )
        elif change.mode == ChannelMemberMode.BANNED:
            self.bans = toggle(self.bans, str(change.value), add)
        elif isinstance(change.mode, ChannelMode):
            self.modes = toggle(self.modes, change.mode, add)
        else:
            raise ValueError("Expected a channel policy change")


@dataclass
class MemberPolicy:
    role: ChannelMemberRole
    modes: list[str]

    @property
    def can_manage(self) -> bool:
        return self.role in (ChannelMemberRole.OWNER, ChannelMemberRole.OPERATOR)

    def apply(self, change: ModeChange):
        adding = change.operation == ModeOperation.ADD
        if isinstance(change.mode, ChannelMemberRole):
            if self.role != ChannelMemberRole.OWNER:
                if adding:
                    self.role = change.mode
                elif self.role == change.mode:
                    self.role = ChannelMemberRole.MEMBER
        elif isinstance(change.mode, ChannelMemberMode):
            self.modes = toggle(self.modes, change.mode, adding)
        else:
            raise ValueError("Expected a member policy change")
