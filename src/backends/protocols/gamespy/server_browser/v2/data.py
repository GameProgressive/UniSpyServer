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


def get_secret_key(game_name: str, session: Session) -> str:
    result = session.query(Games.secret_key).where(Games.game_name == game_name).first()
    secret_key = result[0] if result is not None else None
    if secret_key is None:
        raise SBException(f"{game_name} secret key not found in database")
    return secret_key
