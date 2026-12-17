"""Explicit listener classes. Server names never determine import paths."""

from frontends.nintendo_wifi_connection.protocols.dls1.applications.server_launcher import (
    Service as DLS1ServiceType,
)
from frontends.nintendo_wifi_connection.protocols.game_stats_2.applications.server_launcher import (
    Service as GameStats2ServiceType,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_game_sync.applications.server_launcher import (
    Service as PokemonGameSyncServiceType,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_global_trade_station.applications.server_launcher import (
    Service as PokemonGTSServiceType,
)
from frontends.nintendo_wifi_connection.protocols.mario_kart_wii.applications.server_launcher import (
    Service as MKWRaceServiceType,
)
from frontends.nintendo_wifi_connection.protocols.nintendo_authentication_server.applications.server_launcher import (
    Service as NASServiceType,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_plaza.applications.server_launcher import (
    Service as PokemonPlazaServiceType,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_global_terminal.applications.server_launcher import (
    PokemonGlobalTerminalGen5Service as PokemonGlobalTerminalGen5ServiceType,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_global_terminal.applications.server_launcher import (
    Service as PokemonGlobalTerminalGen4ServiceType,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_validation.applications.server_launcher import (
    Service as PokemonValidationServiceType,
)
from frontends.nintendo_wifi_connection.protocols.wapp.applications.server_launcher import (
    Service as WAPPServiceType,
)
from frontends.nintendo_wifi_connection.protocols.wii_connect_24.applications.server_launcher import (
    Service as WiiConnect24ServiceType,
)

SERVICES = {
    "NAS": NASServiceType,
    "GameStats2": GameStats2ServiceType,
    "DLS1": DLS1ServiceType,
    "WiiConnect24": WiiConnect24ServiceType,
    "WAPP": WAPPServiceType,
    "MKWRace": MKWRaceServiceType,
    "PokemonGTS": PokemonGTSServiceType,
    "PokemonPlaza": PokemonPlazaServiceType,
    "PokemonValidation": PokemonValidationServiceType,
    "PokemonGameSync": PokemonGameSyncServiceType,
    "PokemonGlobalTerminalGen4": PokemonGlobalTerminalGen4ServiceType,
    "PokemonGlobalTerminalGen5": PokemonGlobalTerminalGen5ServiceType,
}


def service_type(name):
    return SERVICES[name]
