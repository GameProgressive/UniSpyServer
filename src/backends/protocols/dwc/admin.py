"""Internal publication endpoints remain disabled without an operator token."""

import os
from hmac import compare_digest

from core.contracts.dwc.http import Request


def authorized(request: Request, env_name: str) -> bool:
    token = os.getenv(env_name, "")
    scheme, _, presented = request.headers.get("authorization", "").partition(" ")
    return bool(
        token.strip()
        and scheme.lower() == "bearer"
        and compare_digest(presented.encode(), token.encode())
    )
