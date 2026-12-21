from frontends.nintendo_wifi_connection.cache import exchange_asset
from .mail import prepare


def exchange(name, request, path, post):
    envelope = prepare(request)
    return exchange_asset(
        request,
        path,
        post,
        envelope,
        "/internal/wiiconnect24/download-content",
        wapp=False,
    )
