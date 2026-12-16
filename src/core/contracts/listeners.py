"""Allowlisted gateways. Only the frontend opens the public addresses."""

from core.settings import runtime_options
from typing import Literal, NamedTuple

MiB = 1024**2


class Endpoint(NamedTuple):
    family: str
    module: str
    env: str
    port: int
    transport: Literal["http", "udp", "ea", "medius", "blaze", "np", "ladder"] = "http"
    path: str = "/"
    limit: int = 2 * MiB
    local: bool = False


# Registration names are stable even when ports or bind addresses are overridden.
ENDPOINTS = {
    "FESL": Endpoint("ea", "fesl", "FESL_CLIENT_BIND", 18270, "ea", "/client", 16384),
    "FESLServer": Endpoint(
        "ea", "fesl", "FESL_SERVER_BIND", 18051, "ea", "/server", 16384
    ),
    "Theater": Endpoint(
        "ea", "theater", "THEATER_CLIENT_BIND", 18275, "ea", "/client", 16384
    ),
    "TheaterServer": Endpoint(
        "ea", "theater", "THEATER_SERVER_BIND", 18056, "ea", "/server", 16384
    ),
    "TheaterUDP": Endpoint(
        "ea", "theater", "THEATER_CLIENT_BIND", 18275, "udp", "/client", 16384
    ),
    "TheaterServerUDP": Endpoint(
        "ea", "theater", "THEATER_SERVER_BIND", 18056, "udp", "/server", 16384
    ),
    "CNCOnline": Endpoint("ea", "cnc", "CNC_ONLINE_BIND", 8100),
    "CNCLadder": Endpoint(
        "ea", "cnc", "CNC_ONLINE_LADDER_BIND", 4325, "ladder", "/ladder", 16384
    ),
    "CNCMangler": Endpoint(
        "ea", "mangler", "CNC_MANGLER_BIND", 4321, "udp", "/mangler", 20, True
    ),
    "Crysis2": Endpoint("ea", "crysis2", "CRYSIS2_BIND", 8099, limit=64 * MiB),
    "BlazeRedirector": Endpoint(
        "ea", "blaze", "BLAZE_REDIRECTOR_BIND", 42127, "blaze", limit=64 * MiB
    ),
    "MUIS": Endpoint("sce", "muis", "MUIS_BIND", 10071, "medius", limit=8199),
    "MUISApi": Endpoint("sce", "muis", "MUIS_HTTP_BIND", 8171, local=True),
    "MAS": Endpoint("sce", "mas", "MAS_BIND", 10075, "medius", limit=8199),
    "MLS": Endpoint("sce", "mls", "MLS_BIND", 10078, "medius", limit=8199),
    "DME": Endpoint("sce", "dme", "DME_BIND", 10079, "medius", limit=8199),
    "DMEUDP": Endpoint("sce", "dme", "DME_UDP_BIND", 10079, "udp", "/dme", 65507),
    "DMENat": Endpoint("sce", "dme", "DME_NAT_BIND", 10070, "udp", "/nat", 65507),
    "DNAS": Endpoint("sce", "dnas", "SCE_DNAS_BIND", 18111, limit=65536, local=True),
    "NP": Endpoint("sce", "np", "NP_BIND", 31313, "np", limit=65535),
    "NPUDP": Endpoint("sce", "np", "NP_UDP_BIND", 3657, "udp", "/np", 65507),
    "SVO": Endpoint("sce", "svo", "SVO_BIND", 10058),
    "SVOExtra": Endpoint("sce", "svo", "SVO_BIND_EXTRA", 10060),
    "PT": Endpoint("gamespy", "pt", "PT_BIND", 8085),
    "Arcade": Endpoint("gamespy", "arcade", "ARCADE_BIND", 8110, limit=16 * MiB),
    "BFMC": Endpoint("gamespy", "bfmc", "BFMC_BIND", 8084),
    "AccountWeb": Endpoint("gamespy", "account_web", "ACCOUNT_WEB_BIND", 8101),
    "Brigades": Endpoint("gamespy", "brigades", "BRIGADES_BIND", 8102),
    "Direct2Game": Endpoint("gamespy", "direct2game", "DIRECT2GAME_BIND", 8083),
    "NWMaster": Endpoint(
        "bioware", "nwmaster", "NWMASTER_BIND", 5121, "udp", "/nwmaster", 65507
    ),
    "TonyHawk": Endpoint("activision", "th", "TH_BIND", 8112, limit=96 * 1024),
    "Team17": Endpoint("team17", "content", "TEAM17_CONTENT_BIND", 8113),
    "PublicAPI": Endpoint("public_api", "service", "PUBLIC_API_BIND", 8114, local=True),
}
GROUPS = {
    "ea": ("ea",),
    "sce": ("sce",),
    "publishers": ("gamespy", "bioware", "activision", "team17", "public_api"),
}


def rpc_token() -> str:
    token = runtime_options.get("UNISPY_GATEWAY_RPC_TOKEN", "")
    if (
        len(token) < 32
        or not token.isascii()
        or not token.isprintable()
        or " " in token
    ):
        raise ValueError(
            "Set UNISPY_GATEWAY_RPC_TOKEN to a shared service credential (32+ characters)"
        )
    return token
