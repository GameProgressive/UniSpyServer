import re

from ..aggregates.enums import Route
from ..contracts.responses import _reply
from . import handlers


class Switcher:
    @staticmethod
    def dispatch(node, h):
        if h.command == "GET" and h.path in (Route.NODE, Route.CLUSTER):
            return handlers.InfoHandler(node).handle(h.path == Route.CLUSTER)
        if h.command == "POST" and h.path == Route.SESSIONS:
            return handlers.CreateHandler(node).handle(h)
        if match := re.fullmatch("/v1/sessions/([0-9a-f]{32})(/participants)?", h.path):
            if match[2]:
                if h.command == "POST":
                    return handlers.AddHandler(node).handle(h, match[1])
            elif h.command == "GET":
                return handlers.SessionHandler(node).handle(match[1])
            elif h.command == "DELETE":
                return handlers.RemoveHandler(node).handle(match[1])
        return _reply({"error": "route not found"}, 404)
