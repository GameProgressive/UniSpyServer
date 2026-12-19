import re

from frontends.library.transport.local import LocalSwitcher
from frontends.relay.aggregates.enums import Route
from frontends.relay.contracts.responses import _reply

from . import handlers


class Switcher(LocalSwitcher):
    def __init__(self, client, request):
        super().__init__(client, request.command)
        self.request = request

    def _process_raw_request(self):
        h = self.request
        if h.command == "GET" and h.path in (Route.NODE, Route.CLUSTER):
            return self.run(handlers.InfoHandler, h.path == Route.CLUSTER)
        if h.command == "POST" and h.path == Route.SESSIONS:
            return self.run(handlers.CreateHandler, h)
        if match := re.fullmatch("/v1/sessions/([0-9a-f]{32})(/participants)?", h.path):
            if match[2]:
                if h.command == "POST":
                    return self.run(handlers.AddHandler, h, match[1])
            elif h.command == "GET":
                return self.run(handlers.SessionHandler, match[1])
            elif h.command == "DELETE":
                return self.run(handlers.RemoveHandler, match[1])
        return _reply({"error": "route not found"}, 404)
