from typing import ClassVar

import sqlalchemy as sa
from sqlalchemy.orm import mapped_column

from . import ProtocolBase


class Team17ContentResources(ProtocolBase):
    __tablename__ = "content_resources"
    __table_args__: ClassVar = {"schema": "team17"}
    resource_id = mapped_column(sa.BigInteger, primary_key=True)
    title_key = mapped_column(sa.Text, nullable=False)
    host = mapped_column(sa.Text, nullable=False)
    path = mapped_column(sa.Text, nullable=False)
    content_type = mapped_column(sa.Text, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)
    cache_control = mapped_column(sa.Text, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class Team17Titles(ProtocolBase):
    __tablename__ = "titles"
    __table_args__: ClassVar = {"schema": "team17"}
    title_key = mapped_column(sa.Text, primary_key=True)
    display_name = mapped_column(sa.Text, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
