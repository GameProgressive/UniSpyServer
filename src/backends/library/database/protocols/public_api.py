from typing import ClassVar

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import mapped_column

from . import ProtocolBase


class PublicApiCatalog(ProtocolBase):
    __tablename__ = "catalog"
    __table_args__: ClassVar = {"schema": "public_api"}
    game_id = mapped_column(sa.Integer, primary_key=True)
    title = mapped_column(sa.Text, nullable=True)
    release_year = mapped_column(sa.Integer, nullable=True)
    genre = mapped_column(sa.Text, nullable=True)
    studio = mapped_column(sa.Text, nullable=True)
    description = mapped_column(sa.Text, nullable=True)
    cover_url = mapped_column(sa.Text, nullable=True)
    platforms = mapped_column(sa.ARRAY(sa.Text), nullable=False)
    aliases = mapped_column(sa.ARRAY(sa.Text), nullable=False)
    services = mapped_column(sa.ARRAY(sa.Text), nullable=False)
    featured = mapped_column(sa.Boolean, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class PublicApiGames(ProtocolBase):
    __tablename__ = "games"
    __table_args__: ClassVar = {"schema": "public_api"}
    game_id = mapped_column(sa.Integer, primary_key=True)
    slug = mapped_column(sa.Text, nullable=True)
    game_name = mapped_column(sa.String, nullable=True)
    title = mapped_column(sa.Text, nullable=True)
    release_year = mapped_column(sa.Integer, nullable=True)
    genre = mapped_column(sa.Text, nullable=True)
    studio = mapped_column(sa.Text, nullable=True)
    description = mapped_column(sa.Text, nullable=True)
    cover_url = mapped_column(sa.Text, nullable=True)
    platforms = mapped_column(sa.ARRAY(sa.Text), nullable=True)
    aliases = mapped_column(sa.ARRAY(sa.Text), nullable=True)
    services = mapped_column(sa.ARRAY(sa.Text), nullable=True)
    featured = mapped_column(sa.Boolean, nullable=True)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=True)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=True)


class PublicApiProfileClaims(ProtocolBase):
    __tablename__ = "profile_claims"
    __table_args__: ClassVar = {"schema": "public_api"}
    id = mapped_column(sa.BigInteger, primary_key=True)
    subject = mapped_column(sa.Text, nullable=False)
    profile_id = mapped_column(sa.Integer, nullable=False)
    subprofile_id = mapped_column(sa.Integer, nullable=False)
    claimed_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class PublicApiServers(ProtocolBase):
    __tablename__ = "servers"
    __table_args__: ClassVar = {"schema": "public_api"}
    id = mapped_column(sa.Integer, primary_key=True)
    slug = mapped_column(sa.Text, nullable=True)
    title = mapped_column(sa.Text, nullable=True)
    game_name = mapped_column(sa.String, nullable=True)
    data = mapped_column(pg.JSONB, nullable=True)
    update_time = mapped_column(sa.DateTime, nullable=True)
