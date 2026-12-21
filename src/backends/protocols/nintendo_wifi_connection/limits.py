"""Bound internal HTTP submissions independently of console framing."""

from core.contracts.nintendo_wifi_connection.http import Request
from core.contracts.nintendo_wifi_connection.services import ServiceName, body_limit


def check_submission(service: ServiceName, request: Request) -> int:
    if request.method == "TCP":
        return 405
    return 413 if len(request.body) > body_limit(service, request.path) else 0
