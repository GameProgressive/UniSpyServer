from collections.abc import Callable, Mapping


def expired[K, V](
    entries: Mapping[K, V], now: float, deadline: Callable[[V], float]
) -> list[K]:
    """Snapshot keys before callbacks can remove sessions."""
    return [key for key, value in entries.items() if deadline(value) <= now]
