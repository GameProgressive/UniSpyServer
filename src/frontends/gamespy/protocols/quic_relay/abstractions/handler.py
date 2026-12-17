import asyncio

from frontends.library.network.relay.routing import paired
from frontends.library.transport.local import LocalHandler

from ..contracts.results import Route


class RouteHandler(LocalHandler):
    """Only an attached session may refresh or forward a route."""

    def execute(self, server, kind, role, payload):
        route = Route.paired(role)
        leg, other = paired(server.legs, route.role, route.peer)
        leg = self.resolve(server, role, payload, leg, other)
        if not leg or leg.peer is not server:
            return
        leg.last = asyncio.get_running_loop().time()
        self.route(server, kind, leg, other, payload)

    def resolve(self, server, role, payload, leg, other):
        return leg

    def route(self, server, kind, leg, other, payload):
        raise NotImplementedError
