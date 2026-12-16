"""Deliver traffic only between live, ready relay endpoints."""

from collections.abc import Callable, Iterable, Mapping
from contextlib import suppress


def paired[K, P](
    clients: Mapping[K, P], source: K, target: K
) -> tuple[P | None, P | None]:
    """Constant-time lookup for two distinct slots in a larger registry."""
    return clients.get(source), clients.get(target) if source != target else None


def recipients[K, P](
    clients: Mapping[K, P], sender: K, targets: set[K] | None = None
) -> tuple[P, ...]:
    """Select peers from attached members only, excluding the sender."""
    if sender not in clients:
        return ()
    return tuple(
        peer
        for key, peer in clients.items()
        if key != sender and (targets is None or key in targets)
    )


def fanout[T](targets: Iterable[T], send: Callable[[T], None]) -> None:
    for target in targets:
        with suppress(OSError):
            send(target)
