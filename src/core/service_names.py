"""Translate stable protocol identifiers at package and configuration boundaries."""

PLATFORM_PACKAGES = {
    "ea": "electronic_arts",
    "sce": "sony_computer_entertainment",
    "dwc": "nintendo_wifi_connection",
}
PLATFORM_IDS = {package: key for key, package in PLATFORM_PACKAGES.items()}
PROTOCOL_PACKAGES = {
    "gamespy": {
        "natneg": "nat_negotiation",
        "pt": "patch_tracking",
        "relay": "quic_relay",
    },
    "ea": {
        "blaze": "blaze_redirector",
        "cnc": "command_and_conquer",
        "mangler": "command_and_conquer_mangler",
        "crysis2": "crysis_2",
    },
    "dwc": {
        "nas": "nintendo_authentication_server",
        "gamestats2": "game_stats_2",
        "gts": "pokemon_global_trade_station",
        "gamesync": "pokemon_game_sync",
        "plaza": "pokemon_plaza",
        "terminal": "pokemon_global_terminal",
        "vldt": "pokemon_validation",
        "mkw": "mario_kart_wii",
        "wc24": "wii_connect_24",
    },
    "sce": {
        "mas": "medius_authentication_server",
        "mls": "medius_lobby_server",
        "muis": "medius_universe_information_server",
        "dnas": "dynamic_network_authentication_system",
    },
    "activision": {"th": "tony_hawk"},
    "bioware": {"nwmaster": "neverwinter_nights_master"},
}
OPTION_IDS = {
    "electronic_arts": "ea",
    "sony_computer_entertainment": "sce",
    "nintendo_wifi_connection": "dwc",
    "tony_hawk": "th",
    "neverwinter_nights_master": "nwmaster",
    "game_stats_2": "dwc_gamestats2",
    "mario_kart_wii_race": "mkw_race",
    "pokemon_game_sync": "pkmn_gamesync",
    "pokemon_global_terminal_gen4": "pkmn_global_terminal_gen4",
    "pokemon_global_terminal_gen5": "pkmn_global_terminal_gen5",
    "pokemon_global_trade_station": "pkmn_gts",
    "pokemon_plaza": "pkmn_plaza",
    "pokemon_validation": "pkmn_vldt",
    "wii_connect_24": "wiiconnect24",
    "command_and_conquer_mangler": "cnc_mangler",
    "command_and_conquer_matchbot": "cnc_matchbot",
    "command_and_conquer_online": "cnc_online",
    "dynamic_network_authentication_system": "sce_dnas",
    "nintendo_authentication_server": "nas",
    "crysis_2": "crysis2",
    "nat_negotiation": "natneg",
    "patch_tracking": "pt",
    "medius_authentication_server": "mas",
    "medius_lobby_server": "mls",
    "medius_universe_information_server": "muis",
}


def frontend_package(family: str, module: str) -> str:
    platform = PLATFORM_PACKAGES.get(family, family)
    protocol = PROTOCOL_PACKAGES.get(family, {}).get(module, module)
    return f"frontends.{platform}.protocols.{protocol}"


def protocol_id(family: str, package: str) -> str:
    """Resolve a Python service package to its stable protocol identifier."""
    packages = PROTOCOL_PACKAGES.get(family, {})
    return next((key for key, name in packages.items() if name == package), package)
