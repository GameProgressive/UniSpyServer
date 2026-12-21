from frontends.nintendo_wifi_connection.cache import exchange_asset


def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    if request.path != "/internal/wapp/assets" and request.method not in (
        "GET",
        "HEAD",
    ):
        from core.contracts.nintendo_wifi_connection.http import Response

        return Response(status=405)
    envelope["metadata_only"] = request.method == "HEAD"
    return exchange_asset(
        request, path, post, envelope, "/internal/wapp/assets", wapp=True
    )
