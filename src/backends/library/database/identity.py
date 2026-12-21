from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class BackendIdentity(Base):
    __tablename__ = "backend_identity"
    __table_args__ = {"schema": "common"}
    mode: Mapped[str] = mapped_column(primary_key=True)
    id: Mapped[UUID] = mapped_column(unique=True)


class Device(Base):
    __tablename__ = "frontends"
    __table_args__ = {"schema": "common"}
    id: Mapped[UUID] = mapped_column(primary_key=True)
    backend_id: Mapped[UUID]
    renewal_digest: Mapped[bytes]
    disabled: Mapped[bool] = mapped_column(default=False)


class Instance(Base):
    __tablename__ = "frontend_instances"
    __table_args__ = {"schema": "common"}
    frontend_id: Mapped[UUID] = mapped_column(primary_key=True)
    instance_id: Mapped[UUID]
    access_digest: Mapped[bytes]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ClientSession(Base):
    __tablename__ = "client_sessions"
    __table_args__ = {"schema": "common"}
    id: Mapped[UUID] = mapped_column(primary_key=True)
    backend_id: Mapped[UUID]
    frontend_id: Mapped[UUID]
    instance_id: Mapped[UUID]
    owner_id: Mapped[UUID]
    account_id: Mapped[UUID | None]
    platform_session_id: Mapped[UUID | None]
    profile_id: Mapped[int | None] = mapped_column(BigInteger)
    game: Mapped[str]
    service: Mapped[str]
    token_digest: Mapped[bytes]
    ticket_digest: Mapped[bytes | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ClientConnection(Base):
    __tablename__ = "client_connections"
    __table_args__ = {"schema": "common"}
    id: Mapped[UUID] = mapped_column(primary_key=True)
    session_id: Mapped[UUID]
    server_id: Mapped[UUID]
    access_digest: Mapped[bytes | None]
