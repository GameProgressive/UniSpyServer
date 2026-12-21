from core.contracts.nintendo_wifi_connection.http import Response
from frontends.nintendo_wifi_connection.library import pokemon


def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    if request.path == "/internal/pkmn-plaza/runtime-state":
        from .events import prepare
        import struct
        from core.contracts.nintendo_wifi_connection.pokemon_plaza_requests import (
            RuntimeState,
        )

        try:
            envelope["state"] = RuntimeState(**prepare(request.body)).model_dump(
                mode="json"
            )
        except (ValueError, KeyError, struct.error, OverflowError):
            pass
        envelope["body"] = ""
        return Response.model_validate(post(path, envelope), from_attributes=True)
    query = pokemon.parse(request)
    if isinstance(query, Response):
        return query
    del envelope["query"]
    envelope.update(query.model_dump(mode="json", exclude={"headers"}))
    return pokemon.dispatch(query, path, envelope, post, "UNISPY_PKMN_PLAZA_KEY")
