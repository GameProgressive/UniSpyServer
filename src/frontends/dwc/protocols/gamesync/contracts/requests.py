import core.contracts.dwc.gamesync_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonGameSyncRequest(RequestBase):
    model = fnt.PokemonGameSyncRequest
