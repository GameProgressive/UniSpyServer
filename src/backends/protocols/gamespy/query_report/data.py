from datetime import datetime, timedelta
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy import ColumnExpressionArgument, Integer, and_
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    ChatChannelCaches,
    GameServerCaches,
)
from core.contracts.chat.peer_room import PeerRoom
from core.contracts.query_report.enums import GameServerStatus
from core.contracts.query_report.exceptions import QRException
from core.contracts.query_report.game_server_info import (
    GameServerInfo,
)


def __expire_time():
    return datetime.now() - timedelta(seconds=180)


def get_peer_staging_channels(
    game_name: str, group_id: int, session: Session
) -> list[GameServerInfo]:
    """
    todo check where use this function
    """
    assert isinstance(game_name, str)
    assert isinstance(group_id, int)
    staging_name = f"{PeerRoom.StagingRoomPrefix}!{game_name}!*"
    result = (
        session.query(ChatChannelCaches)
        .where(ChatChannelCaches.channel_name == staging_name)
        .all()
    )
    data = []
    for s in result:
        t = {k: v for k, v in s.__dict__.items() if k != "_sa_instance_state"}
        data.append(GameServerInfo(**t))
    return data


def status_update(session: Session, instant_key: str):
    cache = (
        session.query(GameServerCaches)
        .where(GameServerCaches.instant_key == instant_key)
        .first()
    )
    if cache is None:
        raise QRException("No server found, please make sure there is a server.")
    cache.available = True  # type: ignore
    session.flush()


def get_game_server_cache_by_ip_port(
    ip: str, port: int, session: Session
) -> GameServerCaches | None:
    result = (
        session.query(GameServerCaches)
        .where(
            GameServerCaches.host_ip_address == sa.cast(ip, INET),
            GameServerCaches.query_report_port == port,
            GameServerCaches.update_time >= __expire_time(),
        )
        .first()
    )
    return result


def get_game_server_cache_with_instant_key(
    instant_key: str, session: Session
) -> GameServerCaches | None:
    assert isinstance(instant_key, str)
    result = (
        session.query(GameServerCaches)
        .where(
            GameServerCaches.instant_key == instant_key,
            GameServerCaches.update_time >= __expire_time(),
        )
        .first()
    )
    return result


def get_server_info_with_game_name(
    game_name: str, session: Session
) -> GameServerCaches | None:
    assert isinstance(game_name, str)
    result = (
        session.query(GameServerCaches)
        .where(GameServerCaches.game_name == game_name)
        .first()
    )
    return result


def check_game_server_cache_conflict(
    ip: str, port: int, instant_key: str, session: Session
):
    cache = get_server_info_with_ip_and_port(ip, port, session)
    if cache is not None and cache.instant_key != instant_key:
        session.delete(cache)
        session.flush()


def get_server_info_with_ip_and_port(
    ip: str, port: int, session: Session
) -> GameServerInfo | None:
    assert isinstance(ip, str)
    assert isinstance(port, int)
    result = (
        session.query(GameServerCaches)
        .where(
            GameServerCaches.host_ip_address == sa.cast(ip, INET),
            GameServerCaches.query_report_port == port,
            GameServerCaches.update_time >= __expire_time(),
        )
        .first()
    )
    if result is None:
        return None
    data = GameServerInfo(**result.__dict__)
    return data


def remove_server_info(info: GameServerCaches, session: Session) -> None:
    session.delete(info)
    session.flush()


# todo finish the GameServerCaches creation


def create_game_server_cache(info: GameServerCaches, session: Session) -> None:
    session.add(info)
    session.flush()


def update_game_server_cache(
    cache: GameServerCaches,
    instant_key: str | None,
    server_id: UUID,
    host_ip_address: str,
    game_name: str,
    query_report_port: int,
    server_status: GameServerStatus,
    data: dict[str, str],
    session: Session,
) -> None:
    cache.instant_key = instant_key  # type: ignore
    cache.server_id = server_id  # type: ignore
    cache.host_ip_address = host_ip_address  # type: ignore
    cache.game_name = game_name  # type: ignore
    cache.query_report_port = query_report_port  # type: ignore
    cache.update_time = datetime.now()  # type: ignore
    cache.status = server_status  # type: ignore
    cache.data = data  # type: ignore
    session.flush()


def refresh_game_server_cache(client_ip: str, client_port: int, session: Session):
    cache = get_game_server_cache_by_ip_port(client_ip, client_port, session)
    if cache is None:
        raise QRException("no game server cache found, please check the database")
    cache.update_time = datetime.now()  # type: ignore
    session.flush()


def clean_expired_game_server_cache(session: Session):
    session.query(GameServerCaches).where(
        GameServerCaches.update_time < __expire_time()
    ).delete()
    session.flush()


# region Json query


def _get_specific_condition(con: str):
    if ">=" in con:
        name, value = con.split(" >= ")
        return GameServerCaches.data[name]["value"].cast(Integer) >= int(value)
    if "<=" in con:
        name, value = con.split(" <= ")
        return GameServerCaches.data[name]["value"].cast(Integer) <= int(value)
    if ">" in con:
        name, value = con.split(" > ")
        return GameServerCaches.data[name]["value"].cast(Integer) > int(value)
    if "<" in con:
        name, value = con.split(" < ")
        return GameServerCaches.data[name]["value"].cast(Integer) < int(value)
    if "=" in con:
        name, value = con.split(" = ")
        return GameServerCaches.data[name]["value"] == value


def _filter_to_sql_con(filter: str) -> ColumnExpressionArgument[bool]:
    # todo build or queries
    # currently we only support AND condition
    sql_cons = []
    and_conditions = filter.split(" AND ")
    for and_c in and_conditions:
        qq = _get_specific_condition(and_c)
        sql_cons.append(qq)

    # or_queries = []
    # or_condition = filter.split(" OR ")
    # for or_c in or_condition:
    #     and_conditions = filter.split(" AND ")
    #     and_queries = []
    #     for and_c in and_conditions:
    #         qq = _get_specific_condition(and_c)
    #         and_queries.append(qq)

    #     or_queries.append(qq)

    if len(sql_cons) == 1:
        return sql_cons[0]
    return and_(*sql_cons)


if __name__ == "__main__":
    pass
