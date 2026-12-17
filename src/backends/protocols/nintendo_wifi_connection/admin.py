"""Internal publication endpoints remain disabled without an operator token."""

from core.settings import runtime_options
from hmac import compare_digest

from core.contracts.nintendo_wifi_connection.http import Request


def authorized(request: Request, env_name: str) -> bool:
    token = runtime_options.get(env_name, "")
    scheme, _, presented = request.headers.get("authorization", "").partition(" ")
    return bool(
        token.strip()
        and scheme.lower() == "bearer"
        and compare_digest(presented.encode(), token.encode())
    )
