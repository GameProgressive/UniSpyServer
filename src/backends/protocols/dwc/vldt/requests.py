import backends.library.abstractions.contracts as lib
import core.contracts.dwc.services as services
import core.contracts.dwc.vldt_requests as fnt


class RequestBase(lib.RequestBase):
    data: fnt.PokemonValidationRequest


class PokemonValidationRequest(RequestBase):
    data: fnt.PokemonValidationRequest

    def check(self) -> int:
        return services.check_packet(services.ServiceName.VLDT, self.data)
