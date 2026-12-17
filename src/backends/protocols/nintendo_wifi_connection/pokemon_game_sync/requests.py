import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.pokemon_game_sync_requests as fnt
import core.contracts.nintendo_wifi_connection.services as services


class RequestBase(lib.RequestBase):
    data: fnt.PokemonGameSyncRequest


class PokemonGameSyncRequest(RequestBase):
    data: fnt.PokemonGameSyncRequest

    def check(self) -> int:
        return services.check_packet(services.ServiceName.GAMESYNC, self.data)
