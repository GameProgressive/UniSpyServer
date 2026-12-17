"""Service defaults selected by the container entry point."""

import sys

DEPLOYMENTS = {
    "matchbot": {"cnc_matchbot": {"peerchat": "chat:6667"}},
    "ea": {
        "fesl": {
            "tls": "on",
        },
    },
    "game_session_relay": {"urs": {"port_start": "31000", "port_end": "31031"}},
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
    "sce": {},
    "ssl-edge": {
        "ssl_edge": {
            "upstream_addr": "web:80",
        }
    },
}

# Publish only the intended loopback listeners inside isolated container networks.
CONTAINER_LISTENERS = {
    "sce": ("MUISApi", "DNAS"),
    "public_api": ("PublicAPI",),
    "game_session_relay": ("URS",),
    "relay": ("QUICRelay",),
}


def deployment_profile(arguments: list[str]) -> str | None:
    """Select container defaults without importing or starting any listener."""
    profiles = [
        arg.removeprefix("--deployment=")
        for arg in arguments
        if arg.startswith("--deployment=")
    ]
    if not profiles:
        return None
    if len(profiles) != 1 or profiles[0] not in DEPLOYMENTS:
        raise ValueError("Unknown or duplicate deployment profile")
    return profiles[0]


DEPLOYMENT = deployment_profile(sys.argv[1:])
