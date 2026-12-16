from datetime import datetime
from uuid import UUID as UUIDValue

from sqlalchemy import (
    UUID,
    CheckConstraint,
    DateTime,
    Index,
    Text,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import INET, ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class FrontendInfo(Base):
    __tablename__ = "frontend_info"

    __table_args__ = (
        UniqueConstraint(
            "protocol", "server_id", "server_name", name="frontend_identity"
        ),
        CheckConstraint(
            "protocol ~ '^[a-z][a-z0-9_]{0,31}$'", name="frontend_protocol_format"
        ),
        {"schema": "common"},
    )
    protocol: Mapped[str] = mapped_column(
        String(32), default="gamespy", server_default="gamespy"
    )
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    server_id: Mapped[UUIDValue] = mapped_column(UUID, nullable=False)
    instance_id: Mapped[UUIDValue | None] = mapped_column(UUID)
    server_name: Mapped[str] = mapped_column(nullable=False)
    external_ip: Mapped[str] = mapped_column(nullable=False)
    listening_ip: Mapped[str] = mapped_column(INET, nullable=False)
    listening_port: Mapped[int] = mapped_column(nullable=False)
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class RelayLease(Base):
    __tablename__ = "relay_leases"
    __table_args__ = (Index("relay_leases_expiry", "expires_at"), {"schema": "common"})

    owner_id: Mapped[UUIDValue] = mapped_column(UUID, primary_key=True)
    session_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    kind: Mapped[str]
    ttl_seconds: Mapped[int]
    capacity: Mapped[int]
    participants: Mapped[list[str]] = mapped_column(ARRAY(Text))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
