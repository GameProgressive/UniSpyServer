"""Device-generated game session material."""

import secrets
import string


def alphanumeric(size: int) -> str:
    return "".join(
        secrets.choice(string.ascii_letters + string.digits) for _ in range(size)
    )
