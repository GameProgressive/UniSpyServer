"""Account ownership checks for opaque grants. No game password formats."""

from secrets import compare_digest


def owns(presented: str, assigned: str) -> bool:
    return bool(presented and assigned) and compare_digest(
        presented.encode(), assigned.encode()
    )
