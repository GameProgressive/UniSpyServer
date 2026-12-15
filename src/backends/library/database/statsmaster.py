"""One configured Python processor per title and its indexed results."""

from sqlalchemy import ForeignKey, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backends.library.database.gamespy import GameSpyBase


class StatsProcessor(GameSpyBase):
    __tablename__ = "stats_processors"
    game_name: Mapped[str] = mapped_column(Text, primary_key=True)
    package: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(server_default=text("true"))


class StatsScore(GameSpyBase):
    __tablename__ = "stats_scores"
    game_name: Mapped[str] = mapped_column(
        Text,
        ForeignKey("gamespy.stats_processors.game_name", ondelete="CASCADE"),
        primary_key=True,
    )
    category: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.profiles.id", ondelete="CASCADE"), primary_key=True
    )
    values_json: Mapped[dict] = mapped_column(JSONB)
