from core.contracts.dwc.http import Response
from frontends.dwc.library import pokemon


def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    query = pokemon.parse(request)
    if isinstance(query, Response):
        return query
    del envelope["query"]
    envelope["data"] = query.model_dump(mode="json")
    return post(path, envelope)
