"""Compatibility imports for shared frontend primitives."""

from frontends.library.abstractions.client import ClientBase as ClientBase
from frontends.library.abstractions.client import ClientInfoBase as ClientInfoBase


class EasyTimer:
    def __init__(self, interval, refresh_interval) -> None:
        self.interval = interval
        self.refresh_interval = refresh_interval
        self.is_expired = False

    def elapsed(self, s, e) -> None:
        print()
        pass

    def start(self) -> None:
        pass

    def refresh_last_active_time(self) -> None:
        pass

    def dispose(self) -> None:
        pass
