import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.services as services
import core.contracts.nintendo_wifi_connection.pokemon_validation_requests as fnt


class RequestBase(lib.RequestBase):
    data: fnt.PokemonValidationRequest


class PokemonValidationRequest(RequestBase):
    data: fnt.PokemonValidationRequest

    def check(self) -> int:
        return services.check_packet(services.ServiceName.VLDT, self.data)
