"""Explicit listener selection for desktop launches. No implicit fallback."""

import argparse
from contextlib import ExitStack
from importlib import import_module

from frontends.app import gamespy_services
from frontends.dns.aggregates.resolver import Settings, load
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory

GROUPS = {
    "gamespy": (),
    "electronic_arts": (
        "blaze_redirector",
        "command_and_conquer",
        "command_and_conquer_mangler",
        "crysis_2",
        "fesl",
        "theater",
    ),
    "nintendo_wifi_connection": (
        "dls1",
        "game_stats_2",
        "mario_kart_wii",
        "nintendo_authentication_server",
        "pokemon_game_sync",
        "pokemon_global_terminal",
        "pokemon_global_trade_station",
        "pokemon_plaza",
        "pokemon_validation",
        "wapp",
        "wii_connect_24",
    ),
    "sony_computer_entertainment": (
        "dme",
        "dynamic_network_authentication_system",
        "medius_authentication_server",
        "medius_lobby_server",
        "medius_universe_information_server",
        "np",
        "svo",
    ),
    "activision": ("tony_hawk",),
    "bioware": ("neverwinter_nights_master",),
    "team17": ("content",),
}


def scoped_dns(settings: Settings, groups: list[str]) -> Settings:
    if not groups or any(g not in GROUPS or g not in settings.domains for g in groups):
        raise ValueError("Missing or unknown DNS group")
    return settings.model_copy(
        update={"domains": {g: settings.domains[g] for g in groups}}
    )


def listeners(groups: list[str]) -> list[ServiceBase]:
    if not groups or any(g not in GROUPS for g in groups):
        raise ValueError("Select valid frontend groups")
    result: list[ServiceBase] = []
    with ExitStack() as cleanup:
        for group in dict.fromkeys(groups):
            if group == "gamespy":
                batch = gamespy_services()
                for listener in batch:
                    cleanup.callback(listener.stop)
                result.extend(batch)
                continue
            for protocol in GROUPS[group]:
                launcher = import_module(
                    f"frontends.{group}.protocols.{protocol}.applications.server_launcher"
                )
                batch = (
                    launcher.services()
                    if hasattr(launcher, "services")
                    else [launcher.Service()]
                )
                for listener in batch:
                    cleanup.callback(listener.stop)
                result.extend(batch)
        cleanup.pop_all()
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["direct", "dns"])
    parser.add_argument("groups", nargs="+", choices=list(GROUPS))
    args = parser.parse_args()
    if args.mode == "dns":
        from frontends.dns.applications.server_launcher import services

        settings = load()
        if not settings or not settings.enabled:
            parser.error("DNS disabled or missing")
        selected = services(scoped_dns(settings, args.groups))
    else:
        selected = listeners(args.groups)
    ServicesFactory(selected).start()


if __name__ == "__main__":
    main()
