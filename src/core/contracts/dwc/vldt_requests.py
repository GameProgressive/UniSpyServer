import core.contracts.dwc.http as http
import core.contracts.dwc.pokemon as pokemon


class PokemonValidationRequest(http.Request):
    records: list[pokemon.Record | None]
