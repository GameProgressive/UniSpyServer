"""Allowlisted gateways. Only the frontend opens the public addresses."""

from typing import Literal, NamedTuple

MiB = 1024**2


class Endpoint(NamedTuple):
    family: str
    module: str
    transport: Literal["http", "udp", "ea", "medius", "blaze", "np", "ladder"] = "http"
    path: str = "/"
    limit: int = 2 * MiB


# Registration names are stable even when ports or bind addresses are overridden.
ENDPOINTS = {
    "FESL": Endpoint("ea", "fesl", "ea", "/client", 16384),
    "FESLServer": Endpoint("ea", "fesl", "ea", "/server", 16384),
    "Theater": Endpoint("ea", "theater", "ea", "/client", 16384),
    "TheaterServer": Endpoint("ea", "theater", "ea", "/server", 16384),
    "TheaterUDP": Endpoint("ea", "theater", "udp", "/client", 16384),
    "TheaterServerUDP": Endpoint("ea", "theater", "udp", "/server", 16384),
    "CNCOnline": Endpoint("ea", "cnc"),
    "CNCLadder": Endpoint("ea", "cnc", "ladder", "/ladder", 16384),
    "CNCMangler": Endpoint("ea", "mangler", "udp", "/mangler", 20),
    "Crysis2": Endpoint("ea", "crysis2", limit=64 * MiB),
    "BlazeRedirector": Endpoint("ea", "blaze", "blaze", limit=64 * MiB),
    "MUIS": Endpoint("sce", "muis", "medius", limit=8199),
    "MUISApi": Endpoint("sce", "muis"),
    "MAS": Endpoint("sce", "mas", "medius", limit=8199),
    "MLS": Endpoint("sce", "mls", "medius", limit=8199),
    "DME": Endpoint("sce", "dme", "medius", limit=8199),
    "DMEUDP": Endpoint("sce", "dme", "udp", "/dme", 65507),
    "DMENat": Endpoint("sce", "dme", "udp", "/nat", 65507),
    "DNAS": Endpoint("sce", "dnas", limit=65536),
    "NP": Endpoint("sce", "np", "np", limit=65535),
    "NPUDP": Endpoint("sce", "np", "udp", "/np", 65507),
    "SVO": Endpoint("sce", "svo"),
    "SVOExtra": Endpoint("sce", "svo"),
    "PT": Endpoint("gamespy", "pt"),
    "Arcade": Endpoint("gamespy", "arcade", limit=16 * MiB),
    "BFMC": Endpoint("gamespy", "bfmc"),
    "AccountWeb": Endpoint("gamespy", "account_web"),
    "Brigades": Endpoint("gamespy", "brigades"),
    "Direct2Game": Endpoint("gamespy", "direct2game"),
    "NWMaster": Endpoint("bioware", "nwmaster", "udp", "/nwmaster", 65507),
    "TonyHawk": Endpoint("activision", "th", limit=96 * 1024),
    "Team17": Endpoint("team17", "content"),
    "PublicAPI": Endpoint("public_api", "service"),
}
GROUPS = {
    "ea": ("ea",),
    "sce": ("sce",),
    "publishers": ("gamespy", "bioware", "activision", "team17", "public_api"),
}
