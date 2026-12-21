import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.pokemon_validation_requests as fnt
import core.contracts.nintendo_wifi_connection.services as services

from ..limits import check_submission


class RequestBase(lib.RequestBase):
    data: fnt.PokemonValidationRequest


class PokemonValidationRequest(RequestBase):
    data: fnt.PokemonValidationRequest

    def check(self) -> int:
        return check_submission(services.ServiceName.VLDT, self.data)
