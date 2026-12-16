"""Authenticated session management for the optional GameSpy UDP relay."""

from hmac import compare_digest

from core.contracts.gateway import Response
from frontends.library.network.http_handler import HttpClient, HttpHandler
from frontends.library.network.http_wire import RateLimit, request_headers, send_reply

from ..aggregates.exceptions import ERRORS
from ..contracts.responses import _reply
from ..node import Node
from .switcher import Switcher


class Control(HttpClient):
    node: Node
    credential: bytes
    rate: RateLimit

    def _call(self, h: HttpHandler):
        if not self.rate.accept(self.connection.remote_ip):
            return Response(status=429)
        if not compare_digest(
            request_headers(h.headers).get("authorization", "").encode(),
            self.credential,
        ):
            return _reply({"error": "unauthorized"}, 401)
        response = Switcher(self, h).handle()
        assert isinstance(response, Response)
        return response

    def on_http_request(self, handler: HttpHandler) -> None:
        try:
            response = self._call(handler)
        except KeyError:
            response = _reply({"error": ERRORS[KeyError][0]}, ERRORS[KeyError][1])
        except ValueError:
            response = _reply({"error": ERRORS[ValueError][0]}, ERRORS[ValueError][1])
        except OverflowError:
            response = Response(status=413)
        except OSError:
            response = _reply({"error": ERRORS[OSError][0]}, ERRORS[OSError][1])
        try:
            send_reply(handler, response)
        except OSError:
            pass
