from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.pokemon_game_sync_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonGameSyncRequest(fnt.PokemonGameSyncRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "PokemonGameSyncRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PokemonGameSyncRequest(**data_dict)
        return data
