"""Shared chat schema. Keep the PeerChat wire-specific fields intact."""

from datetime import datetime
from uuid import UUID as UUIDValue

from sqlalchemy import UUID, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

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
    group_id: Mapped[int] = mapped_column(nullable=False)
    max_num_user: Mapped[int] = mapped_column(nullable=False)
    key_values: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    invited_nicks: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    modes: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    banned_nicks: Mapped[list[str]] = mapped_column(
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

    nick_name: Mapped[str | None] = mapped_column(primary_key=True, nullable=False)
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
    nick_name: Mapped[str] = mapped_column(
        ForeignKey("common.chat_user_caches.nick_name", ondelete="CASCADE"),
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
    is_voiceable: Mapped[bool] = mapped_column(nullable=False)
    is_channel_operator: Mapped[bool] = mapped_column(nullable=False)
    is_channel_creator: Mapped[bool] = mapped_column(nullable=False)
    """
    use to identify a user
    """
    remote_ip: Mapped[str] = mapped_column(INET, nullable=False)
    remote_port: Mapped[int] = mapped_column(nullable=False)
    key_values: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
