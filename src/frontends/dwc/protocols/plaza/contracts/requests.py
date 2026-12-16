import core.contracts.dwc.plaza_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonPlazaRequest(RequestBase):
    model = fnt.PokemonPlazaRequest
