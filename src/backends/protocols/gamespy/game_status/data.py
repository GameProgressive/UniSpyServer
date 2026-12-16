from datetime import UTC, datetime

from sqlalchemy.orm import Session

import core.contracts.game_status.requests as fnt
from backends.library.database.pg_orm import (
    GameStatusSnapShot,
    Profiles,
    PStorage,
    SubProfiles,
)
from backends.protocols.gamespy.game_status import statsmaster
from core.contracts.game_status.enums import PersistStorageType
from core.contracts.game_status.exceptions import GSException


def get_player_data(
    profile_id: int, storage_type: PersistStorageType, data_index: int, session: Session
) -> PStorage | None:
    result = (
        session.query(PStorage)
        .where(
            PStorage.persist_type == storage_type.value,
            PStorage.data_index == data_index,
            PStorage.profile_id == profile_id,
        )
        .first()
    )
    return result


def save_snapshot(
    session: Session, req: fnt.NewGameRequest | fnt.UpdateGameRequest
) -> None:
    if not req.stream_id or not req.game_name or not req.session_key:
        raise GSException("Missing game session")
    query = (
        session.query(GameStatusSnapShot)
        .filter_by(session_key=req.session_key, game_name=req.game_name)
        .filter(GameStatusSnapShot.game_data["stream"].astext == req.stream_id)
    )
    if req.connection_id is not None:
        query = query.filter_by(connection_id=req.connection_id)
    row = query.with_for_update().one_or_none()
    if row is None:
        if isinstance(req, fnt.UpdateGameRequest) and not (
            req.is_local_storage and req.connection_id
        ):
            raise GSException("Unknown game session")
        if req.connection_id is None:
            raise GSException("Missing connection ID")
        row = GameStatusSnapShot(
            connection_id=req.connection_id,
            session_key=req.session_key,
            game_name=req.game_name,
            game_data={
                "stream": req.stream_id,
                "done": False,
                "challenge": req.challenge
                if isinstance(req, fnt.NewGameRequest)
                else None,
            },
        )
        session.add(row)
    if isinstance(req, fnt.UpdateGameRequest) and not (row.game_data or {}).get("done"):
        row.game_data = {
            "stream": req.stream_id,
            "done": req.is_done,
            "challenge": row.game_data.get("challenge"),
            "snapshot": req.game_data,
            "fields": req.fields,
            "disk_log": req.is_local_storage,
        }
        row.update_time = datetime.now(UTC).replace(tzinfo=None)
        if req.is_done:
            statsmaster.process(session, row)


def create_player_data(
    profile_id: int, ptype, dindex, data: str, session: Session
) -> None:
    pd = PStorage(
        profile_id=profile_id, persist_type=ptype, data_index=dindex, data=data
    )
    session.add(pd)
    session.flush()


def update_player_data(pd: PStorage, data: str, session: Session) -> None:
    pd.data = data  # type: ignore
    pd.update_time = datetime.now()  # type: ignore
    session.flush()


def get_profile_id_by_token(token: str, session: Session) -> int:
    assert isinstance(token, str)
    result = (
        session.query(SubProfiles.profile_id)
        .where(SubProfiles.auth_token == token)
        .scalar()
    )
    if result is None:
        raise GSException("No records found in database")
    assert isinstance(result, int)
    return result


def get_profile_id_by_profile_id(profile_id: int, session: Session) -> int:
    assert isinstance(profile_id, int)
    if session.get(Profiles, profile_id) is None:
        raise GSException("Unknown profile")
    return profile_id


def get_profile_id_by_cdkey(cdkey: str, nick_name: str, session: Session) -> int:
    result = (
        session.query(Profiles.id)
        .join(SubProfiles)
        .where(SubProfiles.cd_key_enc == cdkey, Profiles.nick == nick_name)
        .first()
    )
    if result is None:
        return 0
    pid: int = result[0]
    return pid


def game_secret(session: Session, game: str):
    from sqlalchemy import select

    from backends.library.database.pg_orm import Games

    return session.scalar(
        select(Games.secret_key).where(
            Games.game_name == game, Games.disabled.is_(False)
        )
    )
