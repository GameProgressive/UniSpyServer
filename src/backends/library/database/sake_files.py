from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, LargeBinary, String, func
from sqlalchemy.orm import Mapped, mapped_column

from backends.library.database.gamespy import GameSpyBase


class SakeFile(GameSpyBase):
    __tablename__ = "sake_files"
    __table_args__ = (
        Index("sake_files_owner", "game_id", "owner_id"),
        {"schema": "gamespy"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("gamespy.games.game_id"))
    owner_id: Mapped[int] = mapped_column(ForeignKey("gamespy.profiles.id"))
    file_name: Mapped[str | None] = mapped_column(String(255))
    media_type: Mapped[str] = mapped_column(String(127))
    payload: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
