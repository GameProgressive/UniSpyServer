from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.pokemon_global_trade_station_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonGTSRequest(fnt.PokemonGTSRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "PokemonGTSRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PokemonGTSRequest(**data_dict)
        return data
