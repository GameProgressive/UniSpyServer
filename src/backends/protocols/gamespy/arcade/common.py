from sqlalchemy.orm import Session

from backends.services import game_auth
from backends.services.account_grants import owns
from core.contracts.gamespy.arcade_requests import ArcadeRequest

from . import data as storage


def authenticated(db: Session, request: ArcadeRequest) -> int | None:
    pid = request.profile
    if not pid or not request.grant:
        return None
    row = storage.select_users(db, {"pid": pid}).first()
    if row is None or (request.action != "club" and request.owner != row.id):
        return None
    if not game_auth.allows_password(row.account_grant) or not owns(
        request.grant, row.account_grant
    ):
        return None
    return pid
