from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    ChatChannelCaches,
    ChatChannelUserCaches,
    Games,
    GameServerCaches,
    GroupList,
)
from backends.protocols.gamespy.query_report.data import __expire_time
from backends.protocols.gamespy.server_browser.geolocation import locate
from core.contracts.query_report.enums import GameServerStatus
from core.contracts.query_report.game_server_info import (
    GameServerInfo,
)
from core.contracts.query_report.peer_room_info import (
    PeerRoomInfo,
)


def get_peer_group_channel(
    game_name: str, session: Session, channels: dict[int, tuple[str, str]]
) -> list[PeerRoomInfo]:
    # The first read returns catalog IDs. The second resolves occupancy for those IDs.
    group_data = (
        session.query(GroupList)
        .select_from(Games)
        .join(GroupList, (Games.game_id == GroupList.game_id))
        .where(Games.game_name == game_name)
        .all()
    )
    group_info: list[PeerRoomInfo] = []
    for gd in group_data:
        # get the group room info from GroupList

        if gd.group_id not in channels:
            group_info.append(
                PeerRoomInfo(
                    groupid=gd.group_id, game_name=game_name, hostname=gd.room_name
                )
            )
            continue
        room, children = channels[gd.group_id]
        result = (
            session.query(ChatChannelCaches)
            .where(ChatChannelCaches.channel_name == room)
            .first()
        )
        assert isinstance(gd.group_id, int)
        assert isinstance(gd.room_name, str)

        if result is None:
            info = PeerRoomInfo(
                groupid=gd.group_id, game_name=game_name, hostname=gd.room_name
            )
        else:
            assert isinstance(result.channel_name, str)

            assert isinstance(result.max_num_user, int)
            # todo get the peer room extra info
            waiting_player_count = (
                session.query(ChatChannelUserCaches)
                .where(ChatChannelUserCaches.channel_name == result.channel_name)
                .count()
            )
            playing_player_count = (
                session.query(ChatChannelUserCaches)
                .where(
                    ChatChannelUserCaches.channel_name.startswith(
                        children, autoescape=True
                    )
                )
                .count()
            )
            info = PeerRoomInfo(
                groupid=gd.group_id,
                game_name=game_name,
                hostname=gd.room_name,
                locked=bool(result.password),
                max_players=result.max_num_user,
                number_of_players=waiting_player_count + playing_player_count,
                number_of_waiting=waiting_player_count,
                number_of_playing=playing_player_count,
            )

        group_info.append(info)
    return group_info


def get_server_info_list_with_game_name(
    game_name: str, session: Session
) -> list[GameServerInfo]:
    result = (
        session.query(GameServerCaches)
        .where(
            GameServerCaches.game_name == game_name,
            GameServerCaches.update_time >= __expire_time(),
            GameServerCaches.available.is_(True),
            GameServerCaches.status != GameServerStatus.SHUTDOWN,
        )
        .order_by(GameServerCaches.host_ip_address, GameServerCaches.query_report_port)
        .all()
    )
    data = []
    for info in result:
        assert isinstance(info.server_id, UUID)
        assert isinstance(info.host_ip_address, str)
        assert isinstance(info.game_name, str)
        assert isinstance(info.query_report_port, int)
        assert isinstance(info.update_time, datetime)
        assert isinstance(info.status, GameServerStatus)
        assert isinstance(info.data, dict)

        data.append(
            GameServerInfo(
                server_id=info.server_id,
                host_ip_address=info.host_ip_address,
                instant_key=info.instant_key or "",
                game_name=info.game_name,
                query_report_port=info.query_report_port,
                update_time=info.update_time,
                status=info.status,
                country_code=locate(info.host_ip_address),
                data=info.data,
            )
        )
    return data
