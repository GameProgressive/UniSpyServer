"""Recipient selection for authorized room members. Protocol adapters own framing."""

from collections.abc import Callable, Iterable, Iterator


def recipients[T](
    members: Iterable[T], sender: int, slot: Callable[[T], int], mask: int = -1
) -> Iterator[T]:
    """Exclude the sender and deliver once per selected slot, in membership order."""
    seen = {sender}
    for member in members:
        index = slot(member)
        if index < 0 or index in seen or not (mask >> index) & 1:
            continue
        seen.add(index)
        yield member
