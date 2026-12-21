from core.contracts.nintendo_wifi_connection.http import Response
from frontends.nintendo_wifi_connection.cache import exchange_asset
from .mail import prepare


def exchange(name, request, path, post):
    if request.path == "/" and request.method in ("GET", "HEAD"):
        return Response(
            body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
        )
    envelope = prepare(request)
    return exchange_asset(
        request,
        path,
        post,
        envelope,
        "/internal/wiiconnect24/download-content",
        wapp=False,
    )
