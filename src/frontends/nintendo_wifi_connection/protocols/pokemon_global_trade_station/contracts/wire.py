from core.contracts.nintendo_wifi_connection.http import Response
from frontends.nintendo_wifi_connection.library import pokemon

_PREFIXES = {4: "/pokemondpds", 5: "/syachi2ds/web"}
_ACTIONS = {
    "common": ("setProfile",),
    "worldexchange": (
        "info",
        "result",
        "get",
        "delete",
        "return",
        "post",
        "post_finish",
        "search",
        "exchange",
        "exchange_finish",
    ),
    "battletower": ("info", "roomnum", "download", "upload"),
}
_ROUTES = {
    f"{prefix}/{family}/{action}.asp": (generation, family, action)
    for generation, prefix in _PREFIXES.items()
    for family, actions in _ACTIONS.items()
    for action in actions
}


def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    query = pokemon.parse(request)
    if isinstance(query, Response):
        return query
    del envelope["query"]
    envelope.update(query.model_dump(mode="json", exclude={"headers"}))
    route = _ROUTES.get(request.path)
    if route is None:
        if request.path == "/" and request.method in ("GET", "HEAD"):
            return Response(
                body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
            )
        return Response(
            status=404,
            body=b"unknown pokemon route",
            headers={"Content-Type": "text/plain; charset=utf-8"},
        )
    generation, family, action = route
    expected = {
        "post": 292 if generation == 4 else 432,
        "exchange": 296 if generation == 4 else 432,
        "post_finish": 8,
        "exchange_finish": 8,
        "setProfile": 100,
        "download": 2,
        "upload": 239 if generation == 4 else 388,
    }
    invalid = query.size != expected.get(action, query.size)
    if action in ("post", "exchange") and len(query.payload or b"") != (
        292 if generation == 4 else 296
    ):
        invalid = True
    envelope.update(
        generation=generation, family=family, action=action, invalid_shape=invalid
    )
    return pokemon.dispatch(
        query, path, envelope, post, f"UNISPY_PKMN_GTS_GEN{generation}_KEY"
    )
