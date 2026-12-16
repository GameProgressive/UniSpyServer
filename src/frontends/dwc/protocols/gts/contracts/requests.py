from pydantic import BaseModel

import core.contracts.dwc.gts_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonGTSRequest(fnt.PokemonGTSRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "PokemonGTSRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PokemonGTSRequest(**data_dict)
        return data
