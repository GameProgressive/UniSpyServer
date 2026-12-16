from .abstractions import Participant


class Participants[K, P: Participant]:
    """One endpoint per key within a single allocation. Caller owns synchronization."""

    def __init__(self, limit: int):
        self.limit = limit
        self.clients: dict[K, P] = {}

    def attach(self, key: K, client: P) -> None:
        if self.clients.get(key) is client:
            return
        if key in self.clients or len(self.clients) >= self.limit:
            raise ValueError("Endpoint occupied or session full")
        self.clients[key] = client

    def disconnect_all(self) -> None:
        clients, self.clients = self.clients, {}
        for client in clients.values():
            client.on_disconnected()
