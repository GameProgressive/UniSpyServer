from core.contracts.nintendo_wifi_connection.http import Response
from frontends.nintendo_wifi_connection.library import pokemon


def exchange(name, request, path, post):
    if request.path == "/" and request.method in ("GET", "HEAD"):
        return Response(
            body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
        )
    envelope = request.model_dump(mode="json")
    records = (
        pokemon.records(request)
        if request.path == "/pokemon/validate" and request.method == "POST"
        else []
    )
    if isinstance(records, Response):
        return records
    if request.path != "/pokemon/validate" or request.method != "POST":
        return Response(status=405 if request.path == "/pokemon/validate" else 404)
    from .validation import _tail, valid_record

    try:
        tail = _tail()
    except ValueError:
        return Response(status=503)
    results = bytearray([0])
    for record in records:
        valid = valid_record(record)
        if not valid:
            results[0] = 1
        results.extend(bytes(4) if valid else b"\0\0\0\x3c")
    return Response(body=bytes(results) + tail, headers={"Content-Type": "text/plain"})
