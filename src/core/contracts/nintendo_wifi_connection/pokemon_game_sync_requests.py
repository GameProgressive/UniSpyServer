import core.contracts.web_command as web_command

from . import http as http


class PokemonGameSyncRequest(http.FlatRequest, web_command.WebCommand):
    sync_action: str = ""
    session_token: str = ""
    gsid: str = ""
    rom: int | None = None
    language: int | None = None
    dream: int | None = None
