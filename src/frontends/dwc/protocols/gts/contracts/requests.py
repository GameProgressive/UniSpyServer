import core.contracts.dwc.gts_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonGTSRequest(RequestBase):
    model = fnt.PokemonGTSRequest
