from core.contracts.nintendo_wifi_connection.http import Response
from frontends.nintendo_wifi_connection.library import pokemon


def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    records = (
        pokemon.records(request)
        if request.path == "/pokemon/validate" and request.method == "POST"
        else []
    )
    if isinstance(records, Response):
        return records
    del envelope["body"]
    envelope["records"] = [r.model_dump() if r else None for r in records]
    return post(path, envelope)
