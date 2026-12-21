import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.pokemon_plaza_requests as fnt
import core.contracts.nintendo_wifi_connection.services as services

from ..limits import check_submission


class RequestBase(lib.RequestBase):
    data: fnt.PokemonPlazaRequest


class PokemonPlazaRequest(RequestBase):
    data: fnt.PokemonPlazaRequest

    def check(self) -> int:
        return check_submission(services.ServiceName.PLAZA, self.data)
