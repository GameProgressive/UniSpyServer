from typing import ClassVar

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import mapped_column

from . import ProtocolBase


class ActivisionThAssets(ProtocolBase):
    __tablename__ = "th_assets"
    __table_args__: ClassVar = {"schema": "activision"}
    thug2_plain = mapped_column(sa.Boolean, nullable=False)
    host = mapped_column(sa.Text, primary_key=True)
    path = mapped_column(sa.Text, primary_key=True)
    body = mapped_column(sa.LargeBinary, nullable=False)


class ActivisionThPublicationSettings(ProtocolBase):
    __tablename__ = "th_publication_settings"
    __table_args__: ClassVar = {"schema": "activision"}
    singleton = mapped_column(sa.Boolean, primary_key=True)
    upload_quota_bytes = mapped_column(sa.BigInteger, nullable=False)
    upload_quota_files = mapped_column(sa.BigInteger, nullable=False)
    uploads_per_minute = mapped_column(sa.BigInteger, nullable=False)


class ActivisionThReviewers(ProtocolBase):
    __tablename__ = "th_reviewers"
    __table_args__: ClassVar = {"schema": "activision"}
    client_ip = mapped_column(pg.INET, primary_key=True)


class ActivisionThUploadRate(ProtocolBase):
    __tablename__ = "th_upload_rate"
    __table_args__: ClassVar = {"schema": "activision"}
    client_ip = mapped_column(pg.INET, primary_key=True)
    started_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    attempts = mapped_column(sa.BigInteger, nullable=False)


class ActivisionThUploads(ProtocolBase):
    __tablename__ = "th_uploads"
    __table_args__: ClassVar = {"schema": "activision"}
    root = mapped_column(sa.Text, primary_key=True)
    filename = mapped_column(sa.Text, primary_key=True)
    upload = mapped_column(pg.JSONB, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)
    published = mapped_column(sa.Boolean, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class ActivisionThVaults(ProtocolBase):
    __tablename__ = "th_vaults"
    __table_args__: ClassVar = {"schema": "activision"}
    root = mapped_column(sa.Text, primary_key=True)
    filetype = mapped_column(sa.Text, nullable=False)
