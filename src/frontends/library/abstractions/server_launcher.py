import json
import re
import signal
import threading
from collections.abc import Sequence
from contextlib import ExitStack
from contextvars import ContextVar
from typing import final
from uuid import uuid4

import pyfiglet
import schedule
from prettytable import PrettyTable

from core.configs import CONFIG, ServerConfig
from core.log_manager import LogManager, LogWriter
from core.version import VERSION

from ..exceptions.general import UniSpyException
from ..network.backend_client import backend
from ..network.frontend_token import grant
from ..network.websocket import WebSocketListener
from .client import ClientBase
from .connections import (
    NetworkServiceBase,
    ServerParams,
)


# Scoped to construction of a shared frontend, never to worker threads.
shared_http: ContextVar[tuple[str, int] | None] = ContextVar(
    "shared_http", default=None
)


class ServiceBase:
    shared_params: ServerParams | None = None
    requires_backend: bool = True
    config: ServerConfig
    _network_server_cls: type[NetworkServiceBase]
    _client_cls: type[ClientBase]
    _logger: LogWriter
    _network_server: NetworkServiceBase
    _broker: WebSocketListener

    def __init__(
        self,
        config_name: str | ServerConfig,
        client_cls: type[ClientBase],
        network_server_cls: type[NetworkServiceBase],
    ):
        assert issubclass(client_cls, ClientBase)
        assert issubclass(network_server_cls, NetworkServiceBase)
        self.config = (
            CONFIG.servers[config_name] if isinstance(config_name, str) else config_name
        )
        self._instance = uuid4()
        self._scheduler = schedule.Scheduler()
        self._registered = False
        self._network_server_cls = network_server_cls
        self._client_cls = client_cls
        self._create_logger()
        self._create_network_server()

    @property
    def logger_name(self) -> str:
        name = re.sub(r"[^A-Za-z0-9_-]", "_", self.config.server_name)
        module = "gs" if self.config.protocol == "gamespy" else self.config.protocol
        return f"{module}.{name}".lower()

    def _create_logger(self):
        self._logger = LogManager.create(self.logger_name)

    def _websocket_path(self) -> str:
        return f"/{self.config.protocol}/{self.config.server_name}/ws"

    def _server_params(self) -> ServerParams:
        return ServerParams(self.config, self._client_cls, self._logger)

    @final
    def _create_network_server(self):
        assert self._logger is not None
        assert self._network_server_cls is not None
        assert self._client_cls is not None
        endpoint = shared_http.get()
        if endpoint and self.config.server_name not in {"URS", "MUISApi"}:
            from ..network.http_handler import HttpService

            if issubclass(self._network_server_cls, HttpService):
                self.config = self.config.model_copy(
                    update={
                        "listening_address": endpoint[0],
                        "listening_port": endpoint[1],
                    }
                )
                self.shared_params = self._server_params()
                return
        s_param = self._server_params()
        self._network_server = self._network_server_cls(s_param)
        # Register the bound port for ephemeral listeners without mutating CONFIG.
        if self.config.listening_port == 0:
            address = self._network_server._server.server_address
            assert isinstance(address, tuple)
            port = address[1]
            self.config = self.config.model_copy(update={"listening_port": port})
            self._network_server.unispy_param.config = self.config

    def start(self):
        if self.shared_params is None:
            self._network_server.start()

    @final
    def stop(self):
        job = getattr(self, "_heartbeat_job", None)
        if job is not None:
            self._scheduler.cancel_job(job)
        try:
            if hasattr(self, "_broker"):
                self._broker.unsubscribe()
        finally:
            if self.shared_params is None:
                self._network_server.stop()
            if self._registered:
                try:
                    backend.post(
                        self._service_url("unregister"),
                        json=self._registration(),
                        timeout=(0.3, 0.5),
                    )
                except UniSpyException:
                    self._logger.warn("Backend unavailable, lease will expire")
                self._registered = False

    def _registration(self):
        from ..network.envelope import service_body

        return service_body(
            self.config,
            {
                "config": self.config.model_dump(mode="json"),
                "instance": str(self._instance),
            },
        )

    def _service_url(self, action):
        return f"{CONFIG.frontend.backend.http_url}/services/{action}"

    @staticmethod
    def get_data_from_backends(url: str, json_str: str):
        status, data = backend.post_json(
            url,
            data=json_str,
            timeout=(1, 2),
            headers={"Content-Type": "application/json"},
        )
        if status == 409 and url.endswith("/register"):
            raise RuntimeError(
                f"Frontend registration rejected (HTTP 409): {data.get('detail', 'duplicate server ID')}"
            )
        if status != 200:
            raise UniSpyException(f"Backend registration failed (HTTP {status})")
        return data

    @final
    def _heartbeat_to_backend(self, url: str, json_str: str):
        assert isinstance(json_str, str)
        ServiceBase.get_data_from_backends(url, json_str=json_str)

    def _connect_to_backend(self):
        assert self.config is not None
        if CONFIG.unittest.is_collect_request:
            return
        self._heartbeat_to_backend(
            self._service_url("heartbeat" if self._registered else "register"),
            json.dumps(self._registration()),
        )
        self._registered = True

    def _start_websocket(self):
        from urllib.parse import urlencode

        payload = {"server_id": self.config.server_id}
        query = urlencode(payload)
        url = f"{CONFIG.frontend.backend.ws_url}{self._websocket_path()}?{query}"
        self._broker = WebSocketListener(
            name=self.config.server_name,
            url=url,
            logger=self._logger,
            call_back_func=self._client_cls.websocket_message_callback,
        )
        self._broker.subscribe()

    @final
    def start_post_tasks(self):
        if not self.requires_backend:
            return
        # A second factory in the same process must never run this service's jobs.
        self._heartbeat_job = self._scheduler.every(30).seconds.do(self._run_heartbeat)
        if CONFIG.client:
            self._post_task()
        else:
            self._run_heartbeat()

    def _run_heartbeat(self):
        try:
            self._post_task()
        except UniSpyException as exc:
            self._logger.warn(exc.message)

    def _post_task(self):
        self._connect_to_backend()


class ServicesFactory:
    _launchers: Sequence[ServiceBase]

    def __init__(self, launchers: Sequence[ServiceBase]):
        self._launchers = launchers
        LogManager.configure_widths([launcher.logger_name for launcher in launchers])

    def start(self):
        with ExitStack() as cleanup:
            self._stopping = threading.Event()
            if threading.current_thread() is threading.main_thread():
                previous = signal.signal(
                    signal.SIGTERM, lambda *_: self._stopping.set()
                )
                cleanup.callback(signal.signal, signal.SIGTERM, previous)
            cleanup.callback(backend.close)
            for launcher in self._launchers:
                cleanup.callback(launcher.stop)
            if CONFIG.client and any(s.requires_backend for s in self._launchers):
                grant.start(self._stopping)
                assert grant.instance is not None
                for launcher in self._launchers:
                    launcher._instance = grant.instance
            self.__show_unispy_logo()
            # Check ownership before opening routed WebSockets or serving games.
            self._run_post_tasks()
            self._launch_servers()
            print("Server successfully launched.", flush=True)
            print("Press ctr+c to Quit")
            self._keep_running()
            if grant.logout_requested and grant.personal:
                from ..network.envelope import service_body

                listener = next(s for s in self._launchers if s.requires_backend)
                try:
                    backend.post(
                        CONFIG.frontend.backend.http_url + "/identity/sign-out",
                        json=service_body(listener.config, {}),
                        timeout=(1, 3),
                    )
                finally:
                    grant.personal.close()

    def _run_post_tasks(self):
        for launcher in self._launchers:
            launcher.start_post_tasks()

    def __show_unispy_logo(self):
        # display logo
        print(pyfiglet.Figlet().renderText("UniSpy.Server"))
        # display version info
        print(f"version {VERSION}")
        print(self._startup_table())

    def _startup_table(self) -> PrettyTable:
        table = PrettyTable(padding_width=2)
        table.field_names = [
            "Protocol",
            "Server Name",
            "Listening Address",
            "Listening Port",
        ]
        # Display aliases and sorting must not change registration or startup order.
        groups: dict[str, list[tuple[str, str, int]]] = {}
        for launcher in self._launchers:
            config = launcher.config
            module = "unispy" if config.protocol == "relay" else config.protocol
            name = config.server_name
            if config.protocol == "relay" and name == "URS":
                name = "UniSpyRelay"
            groups.setdefault(module, []).append(
                (name, config.listening_address, config.listening_port)
            )

        modules = sorted(groups, key=lambda module: (module != "unispy", module))
        for index, module in enumerate(modules):
            rows = sorted(groups[module])
            for position, row in enumerate(rows):
                divider = position == len(rows) - 1 and index < len(modules) - 1
                table.add_row([module, *row], divider=divider)
        return table

    @final
    def _launch_servers(self) -> None:
        for info in self._launchers:
            info.start()

    @final
    def _keep_running(self):
        try:
            while not self._stopping.wait(1):
                for launcher in self._launchers:
                    launcher._scheduler.run_pending()
        except KeyboardInterrupt:
            self._stopping.set()
        print("UniSpy shutdown.")
