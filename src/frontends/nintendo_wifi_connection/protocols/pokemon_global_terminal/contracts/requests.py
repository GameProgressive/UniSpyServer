from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.pokemon_global_terminal_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonGlobalTerminalRequest(fnt.PokemonGlobalTerminalRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "PokemonGlobalTerminalRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PokemonGlobalTerminalRequest(**data_dict)
        return data
