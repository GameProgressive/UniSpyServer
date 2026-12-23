"""Route only to locally registered HTTP clients. No outbound proxy requests."""

import re
from urllib.parse import unquote

HOSTS = {
    "nas.nintendowifi.net": "NAS",
    "naswii.nintendowifi.net": "NAS",
    "dls1.nintendowifi.net": "DLS1",
    "gamestats2.gs.nintendowifi.net": "GameStats2",
    "gamestats2.nintendowifi.net": "GameStats2",
    "wapp.wii.com": "WAPP",
    "dnas.playstation.org": "DNAS",
    "www.team17.com": "Team17",
    "gamespyid.com": "AccountWeb",
    "gamespyarcade.com": "Arcade",
    "thugonline.com": "TonyHawk",
    "thug2online.com": "TonyHawk",
}
PATHS = {
    "/software/launch": "CNCOnline",
    "/software/downtime.txt": "Arcade",
    "/webdata": "Crysis2",
    "/~steven": "Crysis2",
    "/dnas": "DNAS",
    "/warhawk_svml": "SVO",
    "/levels": "TonyHawk",
    "/gamespy/web": "Team17",
    "/lostpassword.aspx": "AccountWeb",
    "/motd": "PT",
    "/catalogservice.svc": "Direct2Game",
    "/accountservice.svc": "Direct2Game",
    "/purchaseservice.svc": "Direct2Game",
    "/direct2game/direct2game.asmx": "WebServices",
    "/commerceservice/commerceservice.asmx": "WebServices",
    "/brigadesservice.svc": "Brigades",
    "/v1/stats": "PublicAPI",
    "/v1/events": "PublicAPI",
    "/announce": "WAPP",
    "/cgi-bin/account.cgi": "WiiConnect24",
    "/raceservice": "MKWRace",
    "/pokemondpds/web/enc/lobby": "PokemonPlaza",
    "/dsio": "PokemonGameSync",
    "/pokemon/validate": "PokemonValidation",
    "/st_highscore": "WebServices",
    "/ac": "NAS",
    "/pr": "NAS",
    "/download": "DLS1",
    "/authservice": "WebServices",
    "/sakestorageserver": "WebServices",
    "/competitionservice": "WebServices",
    "/bfmc": "BFMC",
    "/pokemondpds": "PokemonGTS",
    "/pokemonplatinumds": "PokemonGTS",
    "/pokemonblackwhite": "PokemonGameSync",
}


class Router:
    def __init__(self, targets, hosts=None):
        self.targets = targets
        self.hosts = {
            **HOSTS,
            **{name.lower() + ".unispy.test": name for name in targets},
        }
        for domain, target in (hosts or {}).items():
            if target not in targets:
                raise ValueError(f"Unknown shared service {target}")
            self.hosts[domain.lower()] = target

    def resolve(self, host, path):
        if not path.startswith("/") or path.startswith("//"):
            return None
        if host and not re.fullmatch(r"[a-zA-Z0-9_.-]+(?::[0-9]{1,5})?", host):
            return None
        domain = host.partition(":")[0].lower().rstrip(".")
        root = path.partition("?")[0].lower()
        segments = unquote(root).lower().replace(chr(92), "/").split("/")
        if "internal" in segments or ".." in segments:
            return None
        name = self.hosts.get(domain)
        if not name:
            for suffix, target in HOSTS.items():
                if domain.endswith("." + suffix):
                    name = target
                    break
        if not name:
            if domain and not (
                domain in {"localhost", "gamespy.com", "nintendowifi.net"}
                or domain.endswith((".gamespy.com", ".nintendowifi.net"))
                or re.fullmatch(r"[0-9.]+", domain)
            ):
                return None
            prefix = max(
                (p for p in PATHS if root == p or root.startswith(p + "/")),
                key=len,
                default="",
            )
            name = PATHS.get(prefix)
            if not name and (
                domain == "gamespy.com" or domain.endswith(".gamespy.com")
            ):
                name = "WebServices"
        return self.targets.get(name)
