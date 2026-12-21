import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.pokemon_global_trade_station_requests as fnt
import core.contracts.nintendo_wifi_connection.services as services

from ..limits import check_submission


class RequestBase(lib.RequestBase):
    data: fnt.PokemonGTSRequest


class PokemonGTSRequest(RequestBase):
    data: fnt.PokemonGTSRequest

    def check(self) -> int:
        return check_submission(services.ServiceName.GTS, self.data)
