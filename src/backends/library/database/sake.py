"""Game-scoped SAKE permissions and single-vote ratings."""

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, text
from sqlalchemy.orm import Mapped, mapped_column

from backends.library.database.gamespy import GameSpyBase


class SakeTablePolicy(GameSpyBase):
    __tablename__ = "sake_table_policies"
    __table_args__ = (CheckConstraint("limit_per_owner >= 0"), {"schema": "gamespy"})

    game_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.games.game_id", ondelete="CASCADE"), primary_key=True
    )
    table_id: Mapped[str] = mapped_column(primary_key=True)
    limit_per_owner: Mapped[int] = mapped_column(server_default=text("0"))
    public_read: Mapped[bool] = mapped_column(server_default=text("false"))
    rateable: Mapped[bool] = mapped_column(server_default=text("true"))
    allow_create: Mapped[bool] = mapped_column(server_default=text("true"))
    owner_update: Mapped[bool] = mapped_column(server_default=text("true"))
    owner_delete: Mapped[bool] = mapped_column(server_default=text("true"))


class SakeRating(GameSpyBase):
    __tablename__ = "sake_ratings"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 0 AND 255"),
        {"schema": "gamespy"},
    )

    record_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.sakestorage.id", ondelete="CASCADE"), primary_key=True
    )
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.profiles.id", ondelete="CASCADE"), primary_key=True
    )
    rating: Mapped[int] = mapped_column(SmallInteger)
