from frontends.nintendo_wifi_connection.cache import exchange_asset


def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    return exchange_asset(
        request, path, post, envelope, "/internal/wapp/assets", wapp=True
    )
