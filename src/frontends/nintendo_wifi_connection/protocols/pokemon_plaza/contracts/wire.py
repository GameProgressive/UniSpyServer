from core.contracts.nintendo_wifi_connection.http import Response
from frontends.nintendo_wifi_connection.library import pokemon


def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    query = pokemon.parse(request)
    if isinstance(query, Response):
        return query
    del envelope["query"]
    envelope.update(query.model_dump(mode="json", exclude={"headers"}))
    return pokemon.dispatch(query, path, envelope, post, "UNISPY_PKMN_PLAZA_KEY")
