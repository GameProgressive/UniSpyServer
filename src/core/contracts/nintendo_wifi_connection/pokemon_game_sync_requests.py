import core.contracts.web_command as web_command

from . import http as http


class PokemonGameSyncRequest(http.FlatRequest, web_command.WebCommand):
    pass
