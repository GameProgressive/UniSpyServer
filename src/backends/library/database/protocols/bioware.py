from typing import ClassVar

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import mapped_column

from . import ProtocolBase


class BiowareBiomasterAccounts(ProtocolBase):
    __tablename__ = "biomaster_accounts"
    __table_args__: ClassVar = {"schema": "bioware"}
    name = mapped_column(sa.Text, primary_key=True)
    account_grant = mapped_column(sa.Text, nullable=False)
    grant_envelope = mapped_column(sa.Text, nullable=False)
    email = mapped_column(sa.Text, nullable=True)


class BiowareBiomasterAvailability(ProtocolBase):
    __tablename__ = "biomaster_availability"
    __table_args__: ClassVar = {"schema": "bioware"}
    account = mapped_column(sa.Text, primary_key=True)
    availability = mapped_column(sa.Integer, nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class BiowareBiomasterBuddies(ProtocolBase):
    __tablename__ = "biomaster_buddies"
    __table_args__: ClassVar = {"schema": "bioware"}
    account = mapped_column(sa.Text, primary_key=True)
    buddy = mapped_column(sa.Text, primary_key=True)
    contact_cost = mapped_column(sa.Integer, nullable=False)


class BiowareBiomasterCdkeys(ProtocolBase):
    __tablename__ = "biomaster_cdkeys"
    __table_args__: ClassVar = {"schema": "bioware"}
    publickey = mapped_column(sa.Text, primary_key=True)
    expansion = mapped_column(sa.SmallInteger, nullable=False)
    first_account = mapped_column(sa.Text, nullable=False)
    status = mapped_column(sa.Text, nullable=False)
    first_seen = mapped_column(sa.DateTime(timezone=True), nullable=False)
    last_seen = mapped_column(sa.DateTime(timezone=True), nullable=False)


class BiowareBiomasterPresence(ProtocolBase):
    __tablename__ = "biomaster_presence"
    __table_args__: ClassVar = {"schema": "bioware"}
    account = mapped_column(sa.Text, primary_key=True)
    ip = mapped_column(pg.INET, nullable=False)
    port = mapped_column(sa.Integer, nullable=False)
    game_port = mapped_column(sa.Integer, nullable=False)
    public_keys = mapped_column(sa.ARRAY(sa.Text), nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=True)


class BiowareBiomasterServers(ProtocolBase):
    __tablename__ = "biomaster_servers"
    __table_args__: ClassVar = {"schema": "bioware"}
    ip = mapped_column(pg.INET, primary_key=True)
    port = mapped_column(sa.Integer, primary_key=True)
    lport = mapped_column(sa.Integer, nullable=False)
    platform = mapped_column(sa.SmallInteger, nullable=False)
    gametype = mapped_column(sa.SmallInteger, nullable=False)
    build = mapped_column(sa.Integer, nullable=False)
    gamespy = mapped_column(sa.SmallInteger, nullable=False)
    expansion = mapped_column(sa.SmallInteger, nullable=False)
    modulename = mapped_column(sa.Text, nullable=True)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
