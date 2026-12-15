"""Browser reads share the authoritative QR server cache."""

from backends.protocols.gamespy.query_report.data import (
    get_game_server_cache_by_ip_port,
    get_peer_group_channel,
    get_secret_key,
    get_server_info_list_with_game_name,
    get_server_info_with_ip_and_port,
)

__all__ = [
    "get_game_server_cache_by_ip_port",
    "get_peer_group_channel",
    "get_secret_key",
    "get_server_info_list_with_game_name",
    "get_server_info_with_ip_and_port",
]
