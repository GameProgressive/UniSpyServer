"""DWC HTTP and Global Terminal framing. Gameplay and storage live in the backend."""

import os
import socket
import socketserver
import struct
from time import monotonic
from uuid import UUID

from core.configs import CONFIG
from core.contracts.dwc.http import MAX_REPLY, Request, Response
from core.contracts.dwc.services import GENERATIONS, ServiceName, body_limit, target
from core.contracts.routes import ROUTES, route_for
from core.exceptions.general import UniSpyException
from frontends.library.network.backend_client import backend
from frontends.library.network.envelope import bind_sender
from frontends.library.network.http_handler import HttpClient, HttpHandler
from frontends.library.network.http_wire import RateLimit, request_headers, send_reply

__all__ = ["Client", "RateLimit", "TerminalHandler", "exchange", "request_headers"]


def dispatch(service: ServiceName, request: Request, post) -> Response:
    from core.contracts.dwc.services import check_packet
    from frontends.dwc import pokemon, terminal

    status = check_packet(service, request)
    if status:
        return Response(status=status)
    path = route_for(service, request)
    envelope = request.model_dump(mode="json")
    if service == ServiceName.WC24:
        from frontends.dwc.mail import prepare as prepare_mail

        return post(path, prepare_mail(request))
    if service in (ServiceName.DLS1, ServiceName.GAMESYNC, ServiceName.MKW):
        from frontends.gateway.web import prepare

        clean, data = prepare(service.value, request)
        return post(
            path, dict(clean.model_dump(mode="json"), data=data.model_dump(mode="json"))
        )
    if service == ServiceName.NAS:
        from core.contracts.dwc.form import decode_dwc_form

        del envelope["body"]
        if request.method == "POST":
            try:
                envelope["fields"] = decode_dwc_form(request.body)
            except ValueError:
                envelope["fields"] = None
    if service == ServiceName.STATS:
        from frontends.dwc import rankings

        return rankings.exchange(request, path, post)
    if service in GENERATIONS:
        del envelope["body"]
        return terminal.exchange(
            request,
            lambda data: post(path, dict(envelope, data=data.model_dump(mode="json"))),
        )
    if service in (ServiceName.GTS, ServiceName.PLAZA):
        query = pokemon.parse(request)
        if isinstance(query, Response):
            return query
        del envelope["query"]
        envelope["data"] = query.model_dump(mode="json")
    if service == ServiceName.VLDT:
        records = (
            pokemon.records(request)
            if request.path == "/pokemon/validate" and request.method == "POST"
            else []
        )
        if isinstance(records, Response):
            return records
        del envelope["body"]
        envelope["records"] = [r.model_dump() if r else None for r in records]
    return post(path, envelope)


def exchange(
    service: ServiceName, request: Request, server_id: UUID, client_port: int
) -> Response:
    return dispatch(
        target(service, request.path),
        request,
        bind_sender(_post, server_id, request.client_ip, client_port),
    )


def _post(path: str, envelope: dict) -> Response:
    import json

    """The caller token authenticates the frontend, independently of console auth."""
    try:
        with backend.post(
            f"{CONFIG.backend.http_url}{path}",
            data=json.dumps(envelope).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + os.environ["UNISPY_DWC_RPC_TOKEN"],
            },
            timeout=(2, 30),
        ) as reply:
            if reply.status_code != 200 or len(reply.content) > 2 * MAX_REPLY:
                return Response(status=502)
            result = reply.json()["result"]
            if path == ROUTES[ServiceName.STATS.value]:
                from core.contracts.dwc.rankings import GameStats2Result

                return GameStats2Result.model_validate(result)
            return Response.model_validate(result)
    except (UniSpyException, ValueError, TypeError, KeyError):
        # A lost reply may follow a committed upload or trade. Never retry here.
        return Response(status=502)


def _http_request(handler: HttpHandler, service: ServiceName, ip: str) -> Request:
    path, _, query = handler.path.partition("?")
    headers = request_headers(handler.headers)
    if "Transfer-Encoding" in handler.headers:
        raise ValueError("Ambiguous message framing")
    data = b""
    if handler.command in {"POST", "PUT"} or "Content-Length" in handler.headers:
        data = handler.read_body(body_limit(service, path))
    return Request.model_validate(
        {
            "method": handler.command,
            "path": path,
            "query": query,
            "client_ip": ip,
            "headers": headers,
            "body": data,
        }
    )


class Client(HttpClient):
    limiter: RateLimit

    def on_http_request(self, handler: HttpHandler) -> None:
        ip = self.connection.remote_ip
        service = ServiceName(self.server_config.server_name)
        try:
            if not self.limiter.accept(ip):
                reply = Response(status=429)
            elif handler.command not in {"GET", "POST", "DELETE", "HEAD", "PUT"}:
                reply = Response(status=405)
            else:
                request = _http_request(handler, service, ip)
                reply = exchange(
                    service,
                    request,
                    self.server_config.server_id,
                    self.connection.remote_port,
                )
        except ValueError:
            reply = Response(status=400)
        except OverflowError:
            reply = Response(status=413)
        except TimeoutError:
            reply = Response(status=408)
        except ConnectionError:
            return
        try:
            send_reply(handler, reply)
        except (ConnectionError, TimeoutError):
            pass


def _receive(sock: socket.socket, size: int) -> bytes:
    deadline = monotonic() + 5
    data = bytearray()
    while len(data) < size:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError
        sock.settimeout(remaining)
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError
        data.extend(chunk)
    return bytes(data)


class TerminalHandler(socketserver.BaseRequestHandler):
    service: ServiceName
    server_id: UUID
    limiter: RateLimit

    def handle(self) -> None:
        ip = self.client_address[0]
        if not self.limiter.accept(ip):
            return
        try:
            prefix = _receive(self.request, 4)
            length = struct.unpack("<I", prefix)[0]
            if not 320 <= length <= 7820:
                return
            message = Request(
                method="TCP",
                path=GENERATIONS[self.service],
                client_ip=ip,
                body=prefix + _receive(self.request, length - 4),
            )
            reply = exchange(
                self.service, message, self.server_id, self.client_address[1]
            )
            if reply.status == 200:
                self.request.settimeout(5)
                self.request.sendall(reply.body)
        except (EOFError, OSError):
            return
