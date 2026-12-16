from .abstractions import Expiring
from .expiration import expired


class Registry[K, S: Expiring](dict[K, S]):
    """Scoped to a listener. Run cleanup under its lock or in its event loop."""

    def due(self, now: float) -> list[S]:
        return [self[key] for key in expired(self, now, lambda entry: entry.expires)]
