import core.contracts.dwc.http as http
import core.contracts.dwc.pokemon as pokemon


class PokemonGlobalTerminalRequest(http.Request):
    command: pokemon.Terminal
