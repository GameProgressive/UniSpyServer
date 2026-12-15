import backends.library.abstractions.contracts as lib
import core.contracts.dwc.gts_requests as fnt
import core.contracts.dwc.services as services


class RequestBase(lib.RequestBase):
    data: fnt.PokemonGTSRequest


class PokemonGTSRequest(RequestBase):
    data: fnt.PokemonGTSRequest

    def check(self) -> int:
        return services.check_packet(services.ServiceName.GTS, self.data)
