"""Bound internal HTTP submissions independently of console framing."""

from core.contracts.nintendo_wifi_connection.http import Request
from core.contracts.nintendo_wifi_connection.services import (
    ServiceName,
    ADMIN_LIMITS,
    MIB,
    GENERATIONS,
)


def submission_limit(service: ServiceName) -> int:
    if service in GENERATIONS:
        return 7820
    if service == ServiceName.NAS:
        return 16384
    return ADMIN_LIMITS.get(service, 2 * MIB)


def check_submission(service: ServiceName, request: Request) -> int:
    if request.method == "TCP":
        return 405
    return 413 if len(request.body) > submission_limit(service) else 0
