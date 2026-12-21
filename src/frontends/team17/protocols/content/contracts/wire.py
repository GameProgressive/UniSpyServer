import re
from ipaddress import IPv6Address

from core.contracts.gateway import Response


def normalize_host(value: str) -> str:
    host = value.strip().lower()
    if host.startswith("["):
        candidate = re.fullmatch(r"\[([a-f0-9.:]+)\](?::[0-9]+)?", host)
        if not candidate:
            raise ValueError("Invalid IPv6 host")
        return str(IPv6Address(candidate[1]))
    host = re.sub(r":[0-9]+$", "", host).rstrip(".")
    if not re.fullmatch(r"[a-z0-9_.-]{1,255}", host):
        raise ValueError("Invalid host")
    return host


def normalize_path(value: str) -> str:
    path = value.strip()
    return path if path.startswith("/") else "/" + path


def exchange(name, request, call):
    if request.method not in ("GET", "HEAD"):
        return Response(status=405)
    try:
        normalize_host(request.headers["host"])
    except (ValueError, KeyError):
        return Response(status=400)
    return call(request)
