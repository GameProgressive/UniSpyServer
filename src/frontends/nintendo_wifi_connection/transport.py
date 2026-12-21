"""DWC HTTP and Global Terminal framing. Gameplay and storage live in the backend."""

import socket
import socketserver
import struct
from time import monotonic

from core.configs import CONFIG
from core.contracts.nintendo_wifi_connection.http import (
    MAX_REPLY,
    NintendoHttpPayload,
    Request,
    Response,
)
from core.contracts.nintendo_wifi_connection.services import (
    GENERATIONS,
    ServiceName,
    body_limit,
    check_packet,
    target,
)
from core.contracts.routes import ROUTES, route_for
from core.exceptions.general import UniSpyException
from frontends.library.network.backend_client import backend
from frontends.library.network.envelope import bind_sender
from frontends.library.network.http_handler import HttpClient, HttpHandler
from frontends.library.network.http_wire import request_headers, send_reply
from frontends.library.network.parameters import listener_params
from frontends.library.network.tcp_handler import TcpConnection, _ThreadingTcpServer
from frontends.library.transport.dispatch import PacketClient, RoutedSwitcher


class ConsoleSwitcher(RoutedSwitcher):
    def _process_raw_request(self):
        name = self.listener(self.name).value
        path = route_for(name, self.packet)
        handler = self._create_cmd_handlers(self.handler_type, self.packet)
        return self.codec(name, self.packet, path, handler.dispatch)


class ConsoleClient(PacketClient):
    def exchange(self, service: ServiceName, packet: Request, post):
        service = target(service, packet.path)
        status = check_packet(service, packet)
        if status:
            return Response(status=status)
        # Shared ranking host can route to GTS or Plaza on this same connection.
        switcher = self.switcher_type
        if service == ServiceName.GTS:
            from frontends.nintendo_wifi_connection.protocols.pokemon_global_trade_station.applications.switcher import (
                Switcher as GtsSwitcher,
            )

            switcher = GtsSwitcher
        elif service == ServiceName.PLAZA:
            from frontends.nintendo_wifi_connection.protocols.pokemon_plaza.applications.switcher import (
                Switcher as PlazaSwitcher,
            )

            switcher = PlazaSwitcher
        response = self.process_packet(
            service.value, packet, post, switcher_type=switcher
        )
        if not isinstance(response, Response):
            raise TypeError("Expected a DWC response")
        return response

    def process(self, packet):
        post = bind_sender(
            _post,
            self.server_config.server_id,
            self.connection.remote_ip,
            self.connection.remote_port,
        )
        return self.exchange(ServiceName(self.server_config.server_name), packet, post)


def _post(path: str, envelope: dict) -> NintendoHttpPayload:
    import json

    from core.contracts.nintendo_wifi_connection.mario_kart_wii_results import (
        MKWRaceResult,
    )

    result_type = (
        MKWRaceResult if path == ROUTES[ServiceName.MKW.value] else NintendoHttpPayload
    )

    try:
        with backend.post(
            f"{CONFIG.frontend.backend.http_url}{path}",
            data=json.dumps(envelope).encode(),
            headers={
                "Content-Type": "application/json",
            },
            timeout=(2, 30),
        ) as reply:
            if reply.status_code != 200 or len(reply.content) > 2 * MAX_REPLY:
                return result_type(status=502)
            result = reply.json()["result"]
            if path == ROUTES[ServiceName.NAS.value]:
                from core.contracts.nintendo_wifi_connection.nintendo_authentication_server_results import (
                    NASResult,
                )

                return NASResult.model_validate(result)
            if path == ROUTES[ServiceName.WC24.value]:
                from core.contracts.nintendo_wifi_connection.wii_connect_24_results import (
                    WiiConnect24Result,
                )

                return WiiConnect24Result.model_validate(result)
            if path == ROUTES[ServiceName.STATS.value]:
                from core.contracts.nintendo_wifi_connection.rankings import (
                    GameStats2Result,
                )

                return GameStats2Result.model_validate(result)
            return result_type.model_validate(result)
    except (UniSpyException, ValueError, TypeError, KeyError):
        # A lost reply may follow a committed upload or trade. Never retry here.
        return result_type(status=502)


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


class Client(ConsoleClient, HttpClient):
    def on_http_request(self, handler: HttpHandler) -> None:
        ip = self.connection.remote_ip
        service = ServiceName(self.server_config.server_name)
        try:
            if not listener_params(self.connection.unispy_param).rate.accept(ip):
                reply = Response(status=429)
            elif handler.command not in {"GET", "POST", "DELETE", "HEAD", "PUT"}:
                reply = Response(status=405)
            else:
                request = _http_request(handler, service, ip)
                reply = self.process(request)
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


class TerminalClient(ConsoleClient):
    def serve(self, sock):
        service = ServiceName(self.server_config.server_name)
        prefix = _receive(sock, 4)
        length = struct.unpack("<I", prefix)[0]
        if not 320 <= length <= 7820:
            return
        reply = self.process(
            Request(
                method="TCP",
                path=GENERATIONS[service],
                client_ip=self.connection.remote_ip,
                body=prefix + _receive(sock, length - 4),
            )
        )
        if reply.status == 200:
            sock.settimeout(5)
            self.log_network_sending(reply.body)
            self.connection.send(reply.body)


class TerminalHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        assert isinstance(self.server, _ThreadingTcpServer)
        if not listener_params(self.server.unispy_param).rate.accept(
            self.client_address[0]
        ):
            return
        conn = TcpConnection(self, self.server.unispy_param)
        client = conn._client
        assert isinstance(client, TerminalClient)
        try:
            conn.on_connected()
            client.serve(self.request)
        except (EOFError, OSError):
            return
        finally:
            conn.on_disconnected()
