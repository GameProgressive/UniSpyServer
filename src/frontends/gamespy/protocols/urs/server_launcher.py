"""Authenticated session management for the optional GameSpy UDP relay."""

import json
import os
import re
import socket
from hmac import compare_digest
from ipaddress import IPv4Address
from uuid import NAMESPACE_URL, uuid5

from core.configs import ServerConfig
from core.contracts.gateway import Response
from core.contracts.urs import AddParticipant, CreateRelay, token
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.library.network.http_handler import HttpClient, HttpHandler, HttpService
from frontends.library.network.http_wire import RateLimit, request_headers, send_reply

from .node import Node


def _reply(data, status=200):
    return Response(
        body=json.dumps(data).encode(),
        status=status,
        headers={"Content-Type": "application/json", "Cache-Control": "no-store"},
    )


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
        if h.command == "GET":
            if h.path == "/v1/node":
                return _reply(self.node.info())
            if h.path == "/v1/cluster/nodes":
                return _reply([self.node.info()])
        if h.command == "POST" and h.path == "/v1/sessions":
            request = CreateRelay.model_validate_json(h.read_body(16384))
            return _reply(self.node.allocate(request), 201)
        if match := re.fullmatch("/v1/sessions/([0-9a-f]{32})(/participants)?", h.path):
            key = match[1]
            if match[2]:
                if h.command == "POST":
                    data = AddParticipant.model_validate_json(h.read_body(1024))
                    return _reply(self.node.update(key, add=data.participant))
            elif h.command == "GET":
                return _reply(self.node.update(key))
            elif h.command == "DELETE":
                self.node.update(key, remove=True)
                return Response(status=204)
        return _reply({"error": "route not found"}, 404)

    def on_http_request(self, handler: HttpHandler) -> None:
        try:
            response = self._call(handler)
        except KeyError:
            response = _reply({"error": "no such session"}, 404)
        except ValueError:
            response = _reply({"error": "invalid request"}, 400)
        except OverflowError:
            response = Response(status=413)
        except OSError:
            response = _reply({"error": "relay unavailable"}, 503)
        try:
            send_reply(handler, response)
        except OSError:
            pass


class Service(ServiceBase):
    def __init__(self):
        bind = os.getenv("UNISPY_URS_API_BIND", "127.0.0.1:30720")
        host, _, port = bind.rpartition(":")
        config = ServerConfig(
            protocol="gamespy",
            server_name="URS",
            server_id=uuid5(NAMESPACE_URL, f"unispy:urs:{socket.gethostname()}:{bind}"),
            listening_address=str(IPv4Address(host)),
            listening_port=int(port),
        )
        auth = ("Bearer " + token()).encode()
        relay = Node()

        class Client(Control):
            credential = auth
            node = relay
            rate = RateLimit(120)

        class Server(HttpService):
            def start(self):
                relay.thread.start()
                super().start()

            def stop(self):
                try:
                    super().stop()
                finally:
                    relay.close()

        try:
            super().__init__(config, Client, Server)
        except Exception:
            relay.close()
            raise


if __name__ == "__main__":
    ServicesFactory([Service()]).start()
