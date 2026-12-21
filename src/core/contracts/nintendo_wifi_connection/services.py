"""Stable registration names and request limits shared by both DWC processes."""

from enum import StrEnum

from .http import Request


class ServiceName(StrEnum):
    NAS = "NAS"
    STATS = "GameStats2"
    DLS1 = "DLS1"
    WAPP = "WAPP"
    WC24 = "WiiConnect24"
    MKW = "MKWRace"
    GTS = "PokemonGTS"
    PLAZA = "PokemonPlaza"
    VLDT = "PokemonValidation"
    GAMESYNC = "PokemonGameSync"
    GEN4 = "PokemonGlobalTerminalGen4"
    GEN5 = "PokemonGlobalTerminalGen5"


GENERATIONS = {ServiceName.GEN4: "/gen4", ServiceName.GEN5: "/gen5"}

_MIB = 1024 * 1024
_ADMIN_LIMITS = {
    ServiceName.DLS1: 4 * _MIB + 16384,
    ServiceName.WAPP: 16 * _MIB,
    ServiceName.WC24: 12 * _MIB,
    ServiceName.MKW: 12 * _MIB,
}


def body_limit(service: ServiceName, path: str) -> int:
    if service in GENERATIONS:
        return 7820
    if service == ServiceName.NAS:
        return 16384
    if path.startswith("/internal/"):
        return _ADMIN_LIMITS.get(service, 2 * _MIB)
    if service == ServiceName.WC24:
        return _MIB
    return 2 * _MIB


def check_packet(service: ServiceName, request: Request) -> int:
    if service in GENERATIONS:
        if (
            request.method != "TCP"
            or request.path != GENERATIONS[service]
            or not 320 <= len(request.body) <= 7820
        ):
            return 400
    elif request.method == "TCP":
        return 405
    if len(request.body) > body_limit(service, request.path):
        return 413
    return 0
