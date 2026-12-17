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
from core.contracts.chat.peer_room import PeerRoom
from core.contracts.query_report.enums import GameServerStatus
from core.contracts.query_report.game_server_info import (
    GameServerInfo,
)
from core.contracts.query_report.peer_room_info import (
    PeerRoomInfo,
)


def get_peer_group_channel(game_name: str, session: Session) -> list[PeerRoomInfo]:
    # Query the database for channels matching the constructed group names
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

        # Construct the group names based on the provided group_ids
        group_room_channel_name = f"{PeerRoom.GroupRoomPrefix}!{gd.group_id}"
        channel_name_prefix_regex = f"{group_room_channel_name}!%"
        # Query the database for channels matching the constructed group names
        result = (
            session.query(ChatChannelCaches)
            .where(ChatChannelCaches.channel_name == group_room_channel_name)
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
                    ChatChannelUserCaches.channel_name.like(channel_name_prefix_regex)
                )
                .count()
            )
            password = result.password if result.password is not None else ""
            assert isinstance(password, str)
            info = PeerRoomInfo(
                groupid=gd.group_id,
                game_name=game_name,
                hostname=gd.room_name,
                password=password,
                maxplayers=result.max_num_user,
                numplayers=waiting_player_count + playing_player_count,
                numwaiting=waiting_player_count,
                numplaying=playing_player_count,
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
                data=locate(info.host_ip_address, info.data),
            )
        )
    return data
