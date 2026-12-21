from core.contracts.nintendo_wifi_connection.http import Response
from frontends.nintendo_wifi_connection.library import pokemon


def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    if request.path == "/internal/pkmn-plaza/runtime-state":
        import struct

        from core.contracts.nintendo_wifi_connection.pokemon_plaza_requests import (
            RuntimeState,
        )

        from .events import prepare

        try:
            envelope["state"] = RuntimeState(**prepare(request.body)).model_dump(
                mode="json"
            )
        except (ValueError, KeyError, struct.error, OverflowError):
            pass
        envelope["body"] = ""
        return Response.model_validate(post(path, envelope), from_attributes=True)
    if request.path != "/" and request.method not in ("GET", "POST"):
        return Response(status=405)
    query = pokemon.parse(request)
    if isinstance(query, Response):
        return query
    del envelope["query"]
    envelope.update(query.model_dump(mode="json", exclude={"headers"}))
    routes = {
        "getSchedule.asp": "schedule",
        "getVIP.asp": "vip",
        "getQuestionnaire.asp": "questionnaire",
        "checkProfile.asp": "profile",
        "submitQuestionnaire.asp": "submit",
    }
    prefix = "/pokemondpds/web/enc/lobby/"
    if request.path.startswith(prefix):
        envelope.update(
            action=routes.get(request.path[len(prefix) :], ""),
            invalid_shape=query.size != 168,
        )
    return pokemon.dispatch(query, path, envelope, post, "UNISPY_PKMN_PLAZA_KEY")
