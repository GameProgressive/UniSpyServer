from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.pokemon_plaza_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonPlazaRequest(fnt.PokemonPlazaRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "PokemonPlazaRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PokemonPlazaRequest(**data_dict)
        return data
