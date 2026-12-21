from typing import Literal

import core.contracts.web_command as web_command

from . import http as http


class PokemonGameSyncRequest(http.FlatRequest, web_command.WebCommand):
    sync_action: Literal[
        "",
        "sleepily.bitlist",
        "account.playstatus",
        "savedata.download",
        "savedata.getbw",
        "worldbattle.download",
        "account.create.upload",
        "account.createdata",
        "savedata.download.finish",
        "savedata.upload",
        "worldbattle.upload",
    ] = ""
    session_token: str = ""
    gsid: str = ""
    rom: int | None = None
    language: int | None = None
    dream: int | None = None
