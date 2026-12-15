"""Issued GameSpy product keys and short-lived Keymaster leases."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    JSON,
    BigInteger,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backends.library.database.gamespy import GameSpyBase


class GCDKey(GameSpyBase):
    __tablename__ = "gcd_keys"
    __table_args__ = (
        UniqueConstraint("product_id", "key_hash"),
        {"schema": "gamespy"},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(BigInteger)
    cd_key: Mapped[str] = mapped_column(Text)
    key_hash: Mapped[str] = mapped_column(
        String(32), Computed("md5(cd_key)", persisted=True)
    )
    enabled: Mapped[bool] = mapped_column(server_default=text("true"))


class GCDKeySession(GameSpyBase):
    __tablename__ = "gcd_key_sessions"
    __table_args__ = (
        Index("gcd_owner", "owner_ip", "owner_port"),
        Index("gcd_expiry", "expires_at"),
        Index("gcd_pending", "frontend_id", "pending_until"),
        {"schema": "gamespy"},
    )

    key_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.gcd_keys.id", ondelete="CASCADE"), primary_key=True
    )
    product_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False
    )
    owner_ip: Mapped[str] = mapped_column(String(15))
    owner_port: Mapped[int]
    user_ip: Mapped[int] = mapped_column(BigInteger)
    session_key: Mapped[int] = mapped_column(BigInteger)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    challenge_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    frontend_id: Mapped[UUID | None]
    pending_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pending: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
