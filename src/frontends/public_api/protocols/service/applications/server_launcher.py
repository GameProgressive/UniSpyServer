from frontends.runtime.launcher import Service as ListenerService
from frontends.runtime.launcher import launch

from ..aggregates.enums import Listener
from .client import Client
from .events import EventClient


class Service(ListenerService):
    http_client = EventClient
    protocol_client = Client
    listeners = tuple(Listener)


if __name__ == "__main__":
    launch(Service)
