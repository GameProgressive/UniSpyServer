import core.contracts.dwc.http as http
import core.contracts.dwc.pokemon as pokemon


class PokemonGTSRequest(http.Request):
    command: pokemon.Query
