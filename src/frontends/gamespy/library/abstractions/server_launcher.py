from uuid import uuid4
import signal
import threading
from types import MappingProxyType
from typing import final

import pyfiglet
from contextlib import ExitStack
from frontends.gamespy.library.network.backend_client import backend
import schedule
from prettytable import PrettyTable

from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.library.abstractions.connections import (
    NetworkServiceBase,
    ServerParams,
)
from frontends.gamespy.library.configs import CONFIG, ServerConfig
from frontends.gamespy.library.exceptions.general import UniSpyException
from frontends.gamespy.library.log.log_manager import LogManager, LogWriter
from frontends.gamespy.library.network.websocket_brocker import WebSocketListener

VERSION = 0.46
_SERVER_FULL_SHORT_NAME_MAPPING = MappingProxyType(
    {
        "PresenceConnectionManager": "PCM",
        "PresenceSearchPlayer": "PSP",
        "GCDKey": "GCDKey",
        "ServerBrowserV1": "SBv1",
        "ServerBrowserV2": "SBv2",
        "QueryReport": "QR",
        "NatNegotiation": "NN",
        "GameStatus": "GS",
        "Chat": "Chat",
        "WebServices": "Web",
        "GameTrafficRelay": "GTR",
    }
)


class ServiceBase:
    config: ServerConfig
    _config_name: str
    _network_server_cls: type[NetworkServiceBase]
    _client_cls: type[ClientBase]
    _logger: LogWriter
    _network_server: NetworkServiceBase
    _available_checker: object
    _broker: WebSocketListener

    def __init__(
        self,
        config_name: str,
        client_cls: type[ClientBase],
        network_server_cls: type[NetworkServiceBase],
    ):
        assert issubclass(client_cls, ClientBase)
        assert issubclass(network_server_cls, NetworkServiceBase)
        assert isinstance(config_name, str)
        assert config_name in CONFIG.servers
        self.config = CONFIG.servers[config_name]
        self._instance = uuid4()
        self._registered = False
        self._network_server_cls = network_server_cls
        self._client_cls = client_cls
        self._create_logger()
        self._create_network_server()

    @final
    def _create_logger(self):
        assert self.config is not None
        short_name = _SERVER_FULL_SHORT_NAME_MAPPING[self.config.server_name]
        self._logger = LogManager.create(short_name)

    @final
    def _create_network_server(self):
        assert self._logger is not None
        assert self._network_server_cls is not None
        assert self._client_cls is not None
        s_param = ServerParams(self.config, self._client_cls, self._logger)
        self._network_server = self._network_server_cls(s_param)

    @final
    def start(self):
        self._network_server.start()

    @final
    def stop(self):
        job = getattr(self, "_heartbeat_job", None)
        if job is not None:
            schedule.cancel_job(job)
        try:
            if hasattr(self, "_broker"):
                self._broker.unsubscribe()
        finally:
            self._network_server.stop()
            if self._registered:
                try:
                    backend.post(self._service_url("unregister"),
                                 json=self.config.model_dump(mode="json"), timeout=(0.3, 0.5))
                except UniSpyException:
                    self._logger.warn("Backend unavailable, lease will expire")
                self._registered = False

    def _service_url(self, action):
        return f"{CONFIG.backend.http_url}/services/{action}?instance={self._instance}"

    @staticmethod
    def get_data_from_backends(url: str, json_str: str):
        status, data = backend.post_json(
            url, data=json_str, timeout=(1, 2), headers={"Content-Type": "application/json"}
        )
        if status != 200:
            raise UniSpyException(f"Backend registration failed (HTTP {status})")
        return data

    @final
    def _heartbeat_to_backend(self, url: str, json_str: str):
        """
        send heartbeat to backends
        """
        assert isinstance(json_str, str)
        ServiceBase.get_data_from_backends(url, json_str=json_str)

    def _connect_to_backend(self):
        """
        check backend availability
        """
        assert self.config is not None
        if CONFIG.unittest.is_collect_request:
            return
        self._heartbeat_to_backend(
            self._service_url("heartbeat" if self._registered else "register"),
            self.config.model_dump_json())
        self._registered = True

    def _start_websocket(self):
        from urllib.parse import urlencode
        payload = {"server_id": self.config.server_id}
        query = urlencode(payload)
        url = f"{CONFIG.backend.ws_url}/GameSpy/{self.config.server_name}/ws?{query}"
        self._broker = WebSocketListener(
            name=self.config.server_name,
            url=url,
            logger=self._logger,
            call_back_func=self._client_cls.websocket_message_callback,
        )
        self._broker.subscribe()

    @final
    def start_post_tasks(self):
        """
        run post tasks
            - set the schedular to send heartbeat info to backend to keep the infomation update
        """
        # launch schedular
        self._heartbeat_job = schedule.every(30).seconds.do(self._run_heartbeat)

    def _run_heartbeat(self):
        # Cover protocol-specific heartbeat calls too (e.g. GameTrafficRelay).
        try:
            self._post_task()
        except UniSpyException as exc:
            self._logger.warn(exc.message)

    def _post_task(self):
        """
        the post task after network server launched
        call this function in server factory
        """
        self._connect_to_backend()


class ServicesFactory:
    _lauchers: list[ServiceBase]

    def __init__(self, launchers: list[ServiceBase]):
        self._lauchers = launchers

    def start(self):
        with ExitStack() as cleanup:
            self._stopping = threading.Event()
            if threading.current_thread() is threading.main_thread():
                previous = signal.signal(signal.SIGTERM, lambda *_: self._stopping.set())
                cleanup.callback(signal.signal, signal.SIGTERM, previous)
            cleanup.callback(backend.close)
            for launcher in self._lauchers:
                cleanup.callback(launcher.stop)
            self.__show_unispy_logo()
            self._launch_servers()
            print("Server successfully launched.")
            print("Press ctr+c to Quit")
            self._run_post_tasks()
            self._keep_running()

    def _run_post_tasks(self):
        """
        run the launcher post task
        """
        for launcher in self._lauchers:
            launcher.start_post_tasks()
        # call all post tasks immediately
        schedule.run_all()

    def __show_unispy_logo(self):
        # display logo
        print(pyfiglet.Figlet().renderText("UniSpy.Server"))
        # display version info
        print(f"version {VERSION}")
        table = PrettyTable()
        table.field_names = [
            "Server Name",
            "Listening Address",
            "Listening Port",
        ]
        for info in self._lauchers:
            table.add_row(
                [
                    info.config.server_name,
                    info.config.listening_address,
                    info.config.listening_port,
                ]
            )
        print(table)

    @final
    def _launch_servers(self) -> None:
        """
        assign data in child class so the related instance can be created here
        """

        for info in self._lauchers:
            info.start()

    @final
    def _keep_running(self):
        try:
            while not self._stopping.wait(1):
                schedule.run_pending()
        except KeyboardInterrupt:
            self._stopping.set()
        print("UniSpy shutdown.")
