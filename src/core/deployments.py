"""Service defaults selected by the container entry point."""

DEPLOYMENT: str | None = None
GATEWAY = {"gateway": {"bind_ip": "0.0.0.0"}}
DEPLOYMENTS = {
    "activision": GATEWAY,
    "bioware": GATEWAY,
    "ea": {
        "gateway": {"bind_ip": "0.0.0.0"},
        "ea": {"services": "Theater,CNCOnline,CNCLadder,CNCMangler,Crysis2"},
        "fesl": {
            "tls": "on",
        },
        "cnc_mangler": {"bind": "hostname:4321"},
    },
    "game_session_relay": {
        "urs": {"api_bind": "0.0.0.0:30720", "port_start": "31000", "port_end": "31031"}
    },
    "gamespy-account_web": GATEWAY,
    "gamespy-arcade": GATEWAY,
    "gamespy-bfmc": GATEWAY,
    "gamespy-brigades": GATEWAY,
    "gamespy-direct2game": GATEWAY,
    "gamespy-pt": GATEWAY,
    "matchbot": {"cnc_matchbot": {"peerchat": "chat:6667"}},
    "public_api": {
        "gateway": {"bind_ip": "0.0.0.0"},
        "public_api": {"bind": "0.0.0.0:8114"},
    },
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
        "gateway": {"bind_ip": "0.0.0.0"},
        "sce": {"services": "MUIS,MAS,MLS,DME,SVO,DNAS"},
        "muis": {"http_bind": "0.0.0.0:8171"},
        "sce_dnas": {"bind": "0.0.0.0:18111"},
    },
    "ssl-edge": {
        "ssl_edge": {
            "bind_addr": "0.0.0.0:443",
            "upstream_addr": "web:80",
        }
    },
    "team17": GATEWAY,
}
