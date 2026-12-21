"""Stable registration names and request limits shared by both DWC processes."""

from enum import StrEnum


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

MIB = 1024 * 1024
ADMIN_LIMITS = {
    ServiceName.DLS1: 4 * MIB + 16384,
    ServiceName.WAPP: 16 * MIB,
    ServiceName.WC24: 12 * MIB,
    ServiceName.MKW: 12 * MIB,
}
