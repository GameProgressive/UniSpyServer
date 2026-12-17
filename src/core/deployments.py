"""Service defaults selected by the container entry point."""

DEPLOYMENT: str | None = None
PUBLISHER_SERVICES: tuple[str, ...] = ()

DEPLOYMENTS = {
    "activision": {},
    "bioware": {},
    "ea": {
        "ea": {"services": "Theater,CNCOnline,CNCLadder,CNCMangler,Crysis2"},
        "fesl": {
            "tls": "on",
        },
    },
    "game_session_relay": {"urs": {"port_start": "31000", "port_end": "31031"}},
    "gamespy-account_web": {},
    "gamespy-arcade": {},
    "gamespy-bfmc": {},
    "gamespy-brigades": {},
    "gamespy-direct2game": {},
    "gamespy-pt": {},
    "matchbot": {"cnc_matchbot": {"peerchat": "chat:6667"}},
    "public_api": {},
    "relay-player": {"relay": {"config": "/run/player/player.json"}},
    "relay": {
        "relay": {
            "config": "/run/relay/server.json",
            "api_url": "http://backends:8080",
            "nat_host": "gamespy-natneg",
            "qr_host": "gamespy-qr",
        }
    },
    "sce": {
        "sce": {"services": "MUIS,MAS,MLS,DME,SVO,DNAS"},
    },
    "ssl-edge": {
        "ssl_edge": {
            "upstream_addr": "web:80",
        }
    },
    "team17": {},
}

# Publish only the intended loopback listeners inside isolated container networks.
CONTAINER_LISTENERS = {
    "sce": ("MUISApi", "DNAS"),
    "public_api": ("PublicAPI",),
    "game_session_relay": ("URS",),
    "relay": ("QUICRelay",),
}
