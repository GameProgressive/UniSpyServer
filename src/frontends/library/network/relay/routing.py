"""Deliver traffic only between live, ready relay endpoints."""

from collections.abc import Callable, Iterable, Mapping
from contextlib import suppress


def forward(source, target, kind, payload):
    if not source.ready or not target or not target.ready or not target.peer:
        return
    target.last = source.last
    target.peer.send(kind, target.role, payload)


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
