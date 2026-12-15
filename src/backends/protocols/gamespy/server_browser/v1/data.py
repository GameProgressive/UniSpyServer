"""Browser reads share the authoritative QR server cache."""

from backends.protocols.gamespy.query_report.data import (
    get_peer_group_channel,
    get_server_info_list_with_game_name,
)

__all__ = ["get_peer_group_channel", "get_server_info_list_with_game_name"]
