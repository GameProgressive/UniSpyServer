from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import launch

from ..aggregates.enums import Listener
from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = tuple(Listener)


if __name__ == "__main__":
    launch(Service)
