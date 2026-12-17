from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.pokemon_validation_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonValidationRequest(fnt.PokemonValidationRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "PokemonValidationRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PokemonValidationRequest(**data_dict)
        return data
