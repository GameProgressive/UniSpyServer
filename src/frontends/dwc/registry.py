from functools import cache
from importlib import import_module

from core.contracts.dwc.services import ServiceName

MODULES = {
    ServiceName("NAS"): "nas",
    ServiceName("GameStats2"): "gamestats2",
    ServiceName("DLS1"): "dls1",
    ServiceName("WAPP"): "wapp",
    ServiceName("WiiConnect24"): "wc24",
    ServiceName("MKWRace"): "mkw",
    ServiceName("PokemonGTS"): "gts",
    ServiceName("PokemonPlaza"): "plaza",
    ServiceName("PokemonValidation"): "vldt",
    ServiceName("PokemonGameSync"): "gamesync",
    ServiceName("PokemonGlobalTerminalGen4"): "terminal",
    ServiceName("PokemonGlobalTerminalGen5"): "terminal",
}


@cache
def service_type(name: ServiceName):
    return import_module(
        f"frontends.dwc.protocols.{MODULES[name]}.applications.server_launcher"
    ).Service
