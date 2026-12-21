"""Authorize the profile bound to a locally verified SDK certificate."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backends.library.database.gamespy import Games, Profiles, Users
from .partner import allows_title


def verify(
    db: Session, identity: tuple[int, int] | None, game_id: int | None = None
) -> int | None:
    """Authorize the identity verified by the trusted local frontend."""
    if not identity:
        return None
    profile, user = identity
    if (
        db.scalar(
            select(Profiles.id)
            .join(Users, Users.id == Profiles.user_id)
            .where(
                Profiles.id == profile,
                Users.id == user,
                Users.banned.is_(False),
                Users.deleted.is_(False),
            )
        )
        is None
    ):
        return None
    if game_id is not None:
        game = db.get(Games, game_id)
        if (
            game is None
            or game.disabled
            or not allows_title(db, profile, game.game_name)
        ):
            return None
    return profile
