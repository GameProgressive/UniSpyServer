"""Shared HTTP and HTTPS frontend. Run python -m frontends.web.app."""

import argparse
import json
from contextlib import ExitStack
from copy import copy
from importlib import import_module
from pathlib import Path
from uuid import uuid4

from prettytable import PrettyTable

from core.listener import ServerConfig, format_event
from frontends.desktop import GROUPS, listeners
from frontends.library.abstractions.server_launcher import (
    ServiceBase,
    ServicesFactory,
    shared_http,
)
from frontends.library.network.http_handler import (
    HttpClient,
    HttpConnection,
    HttpHandler,
    HttpService,
    HttpsService,
)
from frontends.library.network.tcp_handler import SSLService
from frontends.library.network.udp_handler import UdpService

from .display import MODULES, NAMES
from .router import Router


class Entry(ServiceBase):
    requires_backend = False

    @property
    def logger_name(self):
        return "uni.webs" if self.config.server_name == "UniSpyWebSecure" else "uni.web"

    def __init__(self, address, port, secure, router):
        entry = self

        class Handler(HttpHandler):
            def _dispatch(self):
                hosts = self.headers.get_all("Host", [])
                if (
                    len(hosts) > 1
                    or (hosts and not hosts[0])
                    or (not hosts and self.request_version != "HTTP/1.0")
                ):
                    self.send_error(400)
                    return
                params = router.resolve(hosts[0] if hosts else "", self.path)
                if params is None:
                    self.send_error(404)
                    return
                entry._logger.debug(
                    format_event(
                        "route",
                        params.config.server_name,
                        prefix=f"[{self.client_address[0]}:{self.client_address[1]}]",
                    )
                )
                # Keep the listener's rate limiter and peers, but never mutate its
                # registered address while serving concurrent HTTP/HTTPS requests.
                params = copy(params)
                params.config = params.config.model_copy(
                    update={"listening_port": self.connection.getsockname()[1]}
                )
                self.conn = HttpConnection(self, params)
                self.conn.dispatch()

            do_GET = do_POST = do_HEAD = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = (
                _dispatch
            )

        class Plain(HttpService):
            handler_cls = Handler

        class Secure(HttpsService):
            handler_cls = Handler

        config = ServerConfig(
            protocol="unispy",
            server_name="UniSpyWebSecure" if secure else "UniSpyWeb",
            server_id=uuid4(),
            listening_address=address,
            listening_port=port,
        )
        super().__init__(config, HttpClient, Secure if secure else Plain)


class SharedFactory(ServicesFactory):
    def _startup_table(self):
        table = PrettyTable(
            [
                "Protocol",
                "Server Name",
                "Transport",
                "Listening Address",
                "Listening Port",
            ],
            padding_width=2,
        )
        groups = {}
        for service in self._launchers:
            cfg = service.config
            module = (
                "UniSpy"
                if cfg.protocol == "relay"
                else MODULES.get(cfg.protocol, cfg.protocol)
            )
            name = (
                "UniSpyRelay"
                if cfg.server_name == "URS"
                else NAMES.get(cfg.server_name, cfg.server_name)
            )
            kind = service._network_server_cls
            transport = (
                "Shared"
                if service.shared_params
                else next(
                    (
                        label
                        for cls, label in [
                            (HttpsService, "HTTPS"),
                            (HttpService, "HTTP"),
                            (UdpService, "UDP"),
                            (SSLService, "TLS/TCP"),
                        ]
                        if issubclass(kind, cls)
                    ),
                    "TCP",
                )
            )
            groups.setdefault(module, []).append(
                (
                    name,
                    transport,
                    "" if service.shared_params else cfg.listening_address,
                    "" if service.shared_params else str(cfg.listening_port),
                )
            )
        modules = sorted(groups, key=lambda m: (m != "UniSpy", m))
        for module in modules:
            rows = sorted(groups[module])
            for i, row in enumerate(rows):
                table.add_row(
                    [module, *row], divider=i == len(rows) - 1 and module != modules[-1]
                )
        return table


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--address", default="127.0.0.1")
    parser.add_argument("--http-port", type=int, default=80)
    parser.add_argument("--https-port", type=int, default=443)
    parser.add_argument("--hosts", type=Path)
    args = parser.parse_args()
    if not (
        0 < args.http_port < 65536
        and 0 < args.https_port < 65536
        and args.http_port != args.https_port
    ):
        parser.error("Expected two distinct ports in 1..65535")
    with ExitStack() as cleanup:
        token = shared_http.set((args.address, args.http_port))
        try:
            services = listeners(list(GROUPS))
            for item in services:
                cleanup.callback(item.stop)

            for module in [
                "relay",
                "public_api.protocols.service",
                *[
                    "gamespy.protocols." + key
                    for key in (
                        "account_web",
                        "arcade",
                        "bfmc",
                        "brigades",
                        "direct2game",
                        "patch_tracking",
                    )
                ],
            ]:
                item = import_module(
                    "frontends." + module + ".applications.server_launcher"
                ).Service()
                cleanup.callback(item.stop)
                services.append(item)
        finally:
            shared_http.reset(token)
        targets = {
            s.config.server_name: s.shared_params for s in services if s.shared_params
        }
        router = Router(
            targets, json.loads(args.hosts.read_text()) if args.hosts else {}
        )
        for secure, port in enumerate((args.http_port, args.https_port)):
            item = Entry(args.address, port, bool(secure), router)
            cleanup.callback(item.stop)
            services.append(item)
        factory = SharedFactory(services)
        cleanup.pop_all()
        factory.start()


if __name__ == "__main__":
    main()
