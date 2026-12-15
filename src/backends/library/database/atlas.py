"""Persistent competition totals, isolated by title, developer version and ladder."""

from uuid import UUID

from sqlalchemy import BigInteger, String, text
from sqlalchemy.orm import Mapped, mapped_column

from backends.library.database.gamespy import GameSpyBase


class AtlasStatistic(GameSpyBase):
    __tablename__ = "atlas_statistics"

    game_id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    category: Mapped[str] = mapped_column(String(16), primary_key=True)
    scope: Mapped[str] = mapped_column(String(8), primary_key=True)
    owner_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    played: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    wins: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    losses: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    draws: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    disconnects: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    desyncs: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    rating: Mapped[int] = mapped_column(server_default=text("1000"))


class AtlasStatQuery(GameSpyBase):
    __tablename__ = "atlas_stat_queries"

    game_id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    query_id: Mapped[UUID] = mapped_column(primary_key=True)
    scope: Mapped[str] = mapped_column(String(8))
    category: Mapped[str] = mapped_column(String(16))
