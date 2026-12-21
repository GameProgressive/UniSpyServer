from core.contracts.nintendo_wifi_connection.http import Response
from frontends.nintendo_wifi_connection.cache import exchange_asset


def exchange(name, request, path, post):
    if request.path == "/" and request.method in ("GET", "HEAD"):
        return Response(
            body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
        )
    envelope = request.model_dump(mode="json")
    if request.path != "/internal/wapp/assets" and request.method not in (
        "GET",
        "HEAD",
    ):
        return Response(status=405)
    envelope["metadata_only"] = request.method == "HEAD"
    return exchange_asset(
        request, path, post, envelope, "/internal/wapp/assets", wapp=True
    )
