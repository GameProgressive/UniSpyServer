import core.contracts.dwc.vldt_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonValidationRequest(RequestBase):
    model = fnt.PokemonValidationRequest
