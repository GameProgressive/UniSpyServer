"""Shared partner registry and the GameSpy-specific identity bindings."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backends.library.database.base import Base


class Partner(Base):
    __tablename__ = "partner_issuers"
    __table_args__ = (
        CheckConstraint(
            "issuer ~ '^[a-z0-9][a-z0-9_.:-]{0,95}$'", name="issuer_format"
        ),
        {"schema": "common"},
    )
    issuer: Mapped[str] = mapped_column(String(96), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    resolver_url: Mapped[str | None] = mapped_column(Text)


class PartnerRule(Base):
    __tablename__ = "partner_rules"
    __table_args__ = (
        CheckConstraint("partner_id >= 0 AND namespace_id >= 0"),
        {"schema": "common"},
    )
    issuer: Mapped[str] = mapped_column(
        ForeignKey("common.partner_issuers.issuer"), primary_key=True
    )
    partner_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    namespace_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    game_names: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default=text("'{}'::text[]")
    )


class PartnerKey(Base):
    __tablename__ = "partner_keys"
    __table_args__ = (
        CheckConstraint("purpose IN ('request', 'response')"),
        CheckConstraint("not_before < not_after"),
        {"schema": "common"},
    )
    issuer: Mapped[str] = mapped_column(
        ForeignKey("common.partner_issuers.issuer"), primary_key=True
    )
    purpose: Mapped[str] = mapped_column(String(8), primary_key=True)
    key_id: Mapped[str] = mapped_column(String(96), primary_key=True)
    public_key: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    not_before: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    not_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PartnerToken(Base):
    __tablename__ = "partner_tokens"
    __table_args__ = (
        ForeignKeyConstraint(
            ["issuer", "partner_id", "namespace_id"],
            [
                "common.partner_rules.issuer",
                "common.partner_rules.partner_id",
                "common.partner_rules.namespace_id",
            ],
        ),
        Index("partner_token_expiry", "expires_at"),
        {"schema": "common"},
    )
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    issuer: Mapped[str] = mapped_column(String(96))
    partner_id: Mapped[int]
    namespace_id: Mapped[int]
    attributes: Mapped[dict[str, str | None]] = mapped_column(JSONB)
    challenge: Mapped[str] = mapped_column(String(255))
    expires_at: Mapped[int] = mapped_column(BigInteger)
    revoked: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))


class PartnerAccount(Base):
    __tablename__ = "partner_accounts"
    __table_args__ = ({"schema": "gamespy"},)
    issuer: Mapped[str] = mapped_column(
        ForeignKey("common.partner_issuers.issuer"), primary_key=True
    )
    partner_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    account_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("gamespy.users.id"), unique=True)


class PartnerProfile(Base):
    __tablename__ = "partner_profiles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["issuer", "partner_id", "account_key"],
            [
                "gamespy.partner_accounts.issuer",
                "gamespy.partner_accounts.partner_id",
                "gamespy.partner_accounts.account_key",
            ],
        ),
        Index(
            "partner_persona_unique",
            "issuer",
            "partner_id",
            "namespace_id",
            "profile_key",
            unique=True,
            postgresql_where=text("profile_key <> ''"),
        ),
        {"schema": "gamespy"},
    )
    issuer: Mapped[str] = mapped_column(String(96), primary_key=True)
    partner_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    account_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    namespace_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    profile_key: Mapped[str] = mapped_column(String(96), primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.profiles.id"), unique=True
    )
