from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    Games,
)
from backends.protocols.gamespy.query_report.data import (
    get_game_server_cache_by_ip_port as get_game_server_cache_by_ip_port,
)
from backends.protocols.gamespy.query_report.data import (
    get_server_info_with_ip_and_port as get_server_info_with_ip_and_port,
)
from backends.protocols.gamespy.server_browser.v1.data import (
    get_peer_group_channel as get_peer_group_channel,
)
from backends.protocols.gamespy.server_browser.v1.data import (
    get_server_info_list_with_game_name as get_server_info_list_with_game_name,
)
from core.contracts.server_browser.v2.exceptions import (
    SBException,
)


def require_game(game_name: str, session: Session) -> None:
    result = session.query(Games.game_id).where(Games.game_name == game_name).first()
    if result is None:
        raise SBException(f"Unknown game {game_name}")
