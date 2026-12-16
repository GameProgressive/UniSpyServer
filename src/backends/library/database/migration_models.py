"""Database upgrade queries share the migration runner's dedicated transaction."""

from typing import ClassVar, LiteralString, cast

import psycopg
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import psycopg as pg
from sqlalchemy.orm import DeclarativeBase, mapped_column


class MigrationBase(DeclarativeBase):
    pass


class SchemaMigration(MigrationBase):
    __tablename__ = "schema_migrations"
    __table_args__: ClassVar = {"schema": "common"}
    version = mapped_column(sa.Integer, primary_key=True, autoincrement=False)
    name = mapped_column(sa.Text)
    checksum = mapped_column(sa.String(64))
    app_version = mapped_column(sa.Text)
    execution_ms = mapped_column(sa.BigInteger)
    baseline = mapped_column(sa.Boolean)
    applied_at = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.clock_timestamp()
    )


class Namespace(MigrationBase):
    __tablename__ = "pg_namespace"
    __table_args__: ClassVar = {"schema": "pg_catalog"}
    oid = mapped_column(sa.Integer, primary_key=True)
    nspname = mapped_column(sa.Text)


class Relation(MigrationBase):
    __tablename__ = "pg_class"
    __table_args__: ClassVar = {"schema": "pg_catalog"}
    oid = mapped_column(sa.Integer, primary_key=True)
    relnamespace = mapped_column(sa.Integer)
    relname = mapped_column(sa.Text)
    relkind = mapped_column(sa.Text)


class Attribute(MigrationBase):
    __tablename__ = "pg_attribute"
    __table_args__: ClassVar = {"schema": "pg_catalog"}
    attrelid = mapped_column(sa.Integer, primary_key=True)
    attnum = mapped_column(sa.SmallInteger, primary_key=True)
    attname = mapped_column(sa.Text)
    atttypid = mapped_column(sa.Integer)
    atttypmod = mapped_column(sa.Integer)
    attnotnull = mapped_column(sa.Boolean)
    attisdropped = mapped_column(sa.Boolean)


class Constraint(MigrationBase):
    __tablename__ = "pg_constraint"
    __table_args__: ClassVar = {"schema": "pg_catalog"}
    oid = mapped_column(sa.Integer, primary_key=True)
    conrelid = mapped_column(sa.Integer)
    contype = mapped_column(sa.Text)
    conkey = mapped_column(sa.ARRAY(sa.SmallInteger))


def execute(conn: psycopg.Connection, statement):
    # The runner owns the psycopg transaction, including its advisory lock and DDL.
    # Compile the mapped query for that same connection without opening a second pool.
    compiled = statement.compile(
        dialect=pg.dialect(), compile_kwargs={"render_postcompile": True}
    )
    return conn.execute(cast(LiteralString, str(compiled)), compiled.params)
