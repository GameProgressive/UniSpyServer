from sqlalchemy.dialects.postgresql import JSONB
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
    shared: Mapped[bool] = mapped_column(default=False)
    renewal_digest: Mapped[bytes]
    retry_digest: Mapped[bytes | None]
    retry_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disabled: Mapped[bool] = mapped_column(default=False)


class Instance(Base):
    __tablename__ = "frontend_instances"
    __table_args__ = {"schema": "common"}
    frontend_id: Mapped[UUID] = mapped_column(primary_key=True)
    instance_id: Mapped[UUID]
    access_digest: Mapped[bytes]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Node(Base):
    __tablename__ = "backend_instances"
    __table_args__ = {"schema": "common"}
    id: Mapped[UUID] = mapped_column(primary_key=True)
    backend_id: Mapped[UUID]
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AccountLink(Base):
    __tablename__ = "account_links"
    __table_args__ = {"schema": "common"}
    backend_id: Mapped[UUID] = mapped_column(primary_key=True)
    domain: Mapped[str] = mapped_column(primary_key=True)
    account_key: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[UUID]


class ClientSession(Base):
    __tablename__ = "client_sessions"
    __table_args__ = {"schema": "common"}
    id: Mapped[UUID] = mapped_column(primary_key=True)
    backend_id: Mapped[UUID]
    user_id: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Binding(Base):
    __tablename__ = "session_bindings"
    __table_args__ = {"schema": "common"}
    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    session_id: Mapped[UUID]
    frontend_id: Mapped[UUID]
    instance_id: Mapped[UUID]
    remote_id: Mapped[UUID | None]
    token_digest: Mapped[bytes]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ClientConnection(Base):
    token_digest: Mapped[bytes | None]
    __tablename__ = "client_connections"
    __table_args__ = {"schema": "common"}
    id: Mapped[UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[UUID]
    server_id: Mapped[UUID]
    game: Mapped[str]
    service: Mapped[str]
    profile_id: Mapped[int | None] = mapped_column(BigInteger)


class Subscription(Base):
    __tablename__ = "event_subscriptions"
    __table_args__ = {"schema": "common"}
    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    server_id: Mapped[UUID] = mapped_column(primary_key=True)
    topic: Mapped[str] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    node_id: Mapped[UUID]
    stream_id: Mapped[UUID]


class Receipt(Base):
    __tablename__ = "event_receipts"
    __table_args__ = {"schema": "common"}
    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    server_id: Mapped[UUID] = mapped_column(primary_key=True)
    event_id: Mapped[UUID] = mapped_column(primary_key=True)


class SessionPersona(Base):
    __tablename__ = "session_personas"
    __table_args__ = {"schema": "common"}
    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    partner_id: Mapped[int] = mapped_column(primary_key=True)
    namespace_id: Mapped[int] = mapped_column(primary_key=True)
    issuer: Mapped[str]
    attributes: Mapped[dict] = mapped_column(JSONB)
