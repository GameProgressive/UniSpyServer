"""Explicit listener classes. Server names never determine import paths."""

from frontends.dwc.protocols.dls1.applications.server_launcher import (
    Service as DLS1ServiceType,
)
from frontends.dwc.protocols.gamestats2.applications.server_launcher import (
    Service as GameStats2ServiceType,
)
from frontends.dwc.protocols.gamesync.applications.server_launcher import (
    Service as PokemonGameSyncServiceType,
)
from frontends.dwc.protocols.gts.applications.server_launcher import (
    Service as PokemonGTSServiceType,
)
from frontends.dwc.protocols.mkw.applications.server_launcher import (
    Service as MKWRaceServiceType,
)
from frontends.dwc.protocols.nas.applications.server_launcher import (
    Service as NASServiceType,
)
from frontends.dwc.protocols.plaza.applications.server_launcher import (
    Service as PokemonPlazaServiceType,
)
from frontends.dwc.protocols.terminal.applications.server_launcher import (
    PokemonGlobalTerminalGen5Service as PokemonGlobalTerminalGen5ServiceType,
)
from frontends.dwc.protocols.terminal.applications.server_launcher import (
    Service as PokemonGlobalTerminalGen4ServiceType,
)
from frontends.dwc.protocols.vldt.applications.server_launcher import (
    Service as PokemonValidationServiceType,
)
from frontends.dwc.protocols.wapp.applications.server_launcher import (
    Service as WAPPServiceType,
)
from frontends.dwc.protocols.wc24.applications.server_launcher import (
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
