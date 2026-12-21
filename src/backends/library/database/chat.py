"""Shared chat schema. Keep the PeerChat wire-specific fields intact."""

from datetime import datetime
from uuid import UUID as UUIDValue

from sqlalchemy import UUID, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column, synonym

from core.contracts.chat.enums import ChannelMemberMode, ChannelMemberRole

from .base import Base


class ChatChannelCaches(Base):
    __table_args__ = ({"schema": "common"},)
    __tablename__ = "chat_channel_caches"

    channel_name: Mapped[str] = mapped_column(primary_key=True, nullable=False)
    server_id: Mapped[UUIDValue] = mapped_column(UUID, nullable=False)
    creator: Mapped[str | None] = mapped_column()
    game_name: Mapped[str] = mapped_column(nullable=False)
    room_name: Mapped[str] = mapped_column(nullable=False)
    topic: Mapped[str | None] = mapped_column()
    password: Mapped[str | None] = mapped_column()
    grant_envelope: Mapped[str | None] = mapped_column()
    group_id: Mapped[int] = mapped_column(nullable=False)
    max_num_user: Mapped[int] = mapped_column(nullable=False)
    key_values: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    invitations: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    channel_modes: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    ban_rules: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class ChatUserCaches(Base):
    __table_args__ = ({"schema": "common"},)
    """
    each user only have a unique nick caches, but have multiple user caches
    """

    __tablename__ = "chat_user_caches"

    nick_name = synonym("display_name")
    display_name: Mapped[str | None] = mapped_column(primary_key=True, nullable=False)
    server_id: Mapped[UUIDValue] = mapped_column(UUID, nullable=False)
    user_name: Mapped[str | None] = mapped_column()
    game_name: Mapped[str | None] = mapped_column()
    remote_ip: Mapped[str] = mapped_column(INET, nullable=False)
    remote_port: Mapped[int] = mapped_column(nullable=False)
    key_value: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class ChatChannelUserCaches(Base):
    __table_args__ = ({"schema": "common"},)
    __tablename__ = "chat_channel_user_caches"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nick_name = synonym("display_name")
    display_name: Mapped[str] = mapped_column(
        ForeignKey("common.chat_user_caches.display_name", ondelete="CASCADE"),
        nullable=False,
    )
    user_name: Mapped[str] = mapped_column(String, nullable=False)
    channel_name: Mapped[str] = mapped_column(
        ForeignKey("common.chat_channel_caches.channel_name", ondelete="CASCADE"),
        nullable=False,
    )
    server_id: Mapped[UUIDValue] = mapped_column(UUID, nullable=False)
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )
    role: Mapped[str] = mapped_column(
        String, default=ChannelMemberRole.MEMBER, server_default=text("'member'")
    )
    member_modes: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )

    @property
    def is_channel_creator(self) -> bool:
        return self.role == ChannelMemberRole.OWNER

    @property
    def is_channel_operator(self) -> bool:
        return self.role in (ChannelMemberRole.OWNER, ChannelMemberRole.OPERATOR)

    @property
    def is_voiceable(self) -> bool:
        return ChannelMemberMode.VOICE in self.member_modes

    """
    use to identify a user
    """
    remote_ip: Mapped[str] = mapped_column(INET, nullable=False)
    remote_port: Mapped[int] = mapped_column(nullable=False)
    key_values: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
