from http.server import BaseHTTPRequestHandler
from typing import ClassVar, cast

from frontends.gamespy.library.abstractions.client import ClientInfoBase
from frontends.gamespy.library.abstractions.switcher import SwitcherBase
from frontends.gamespy.library.configs import ServerConfig
from frontends.gamespy.library.exceptions.general import UniSpyException
from frontends.gamespy.library.log.log_manager import LogWriter
from frontends.gamespy.library.network.http_handler import (
    HttpClient,
    HttpConnection,
    HttpData,
    HttpHandler,
)
from frontends.gamespy.protocols.web_services.applications.sake_files import handle_file


class ClientInfo(ClientInfoBase):
    pass


class Client(HttpClient):
    client_pool: ClassVar[dict[str, "Client"]] = {}
    _private_request = False

    def __init__(
        self, connection: HttpConnection, server_config: ServerConfig, logger: LogWriter
    ):
        super().__init__(connection, server_config, logger)
        self.info = ClientInfo()
        self.is_log_raw = False

    def log_network_upload(self, data: object) -> None:
        if not self._sensitive(data):
            super().log_network_upload(data)

    def log_network_fetch(self, data: object) -> None:
        if not self._sensitive(data):
            super().log_network_fetch(data)

    def log_network_sending(self, data: str | bytes | HttpData) -> None:
        if not self._sensitive(data):
            super().log_network_sending(data)

    def _sensitive(self, data: object) -> bool:
        if self._private_request:
            return True
        message = str(data).lower()
        return any(
            marker in message
            for marker in (
                "loginprofile",
                "sessiontoken",
                "loginticket",
                "password",
                "authtoken",
                "secretkey",
            )
        )

    def on_http_request(self, handler: HttpHandler) -> None:
        from frontends.gamespy.protocols.game_status.applications.web import (
            serve_statistics,
        )

        if serve_statistics(handler):
            return

        # File transfers must bypass SOAP decoding and raw request logging.
        if not handle_file(handler):
            super().on_http_request(handler)

    def on_received(self, buffer: bytes) -> None:
        try:
            switcher = self._create_switcher(buffer)
        except UnicodeDecodeError:
            cast(BaseHTTPRequestHandler, self.connection.handler).send_error(400)
            return
        except UniSpyException:
            cast(BaseHTTPRequestHandler, self.connection.handler).send_error(404)
            return
        switcher.handle()

    def _create_switcher(self, buffer: bytes | HttpData) -> SwitcherBase:
        import frontends.gamespy.protocols.web_services.modules.atlas.applications.switcher as altas
        import frontends.gamespy.protocols.web_services.modules.auth.applications.switcher as auth
        import frontends.gamespy.protocols.web_services.modules.sake.applications.switcher as sake

        if isinstance(buffer, bytes):
            handler = cast(BaseHTTPRequestHandler, self.connection.handler)
            buffer = HttpData(
                path=handler.path, headers=dict(handler.headers), body=buffer.decode()
            )

        if buffer.path is None:
            raise UniSpyException("invalid http request")
        # Keep sensitive requests and their responses out of all network logs.
        self._private_request = "sakestorageserver/" in buffer.path.lower()
        if not self._private_request:
            http_raw = buffer.model_dump_json()
            self._private_request = self._sensitive(http_raw)
            if not self._private_request:
                self.log_network_receving(http_raw)
        if (
            "SakeStorageServer/StorageServer.asmx" in buffer.path
            or "SakeStorageServer/Public/StorageServer.asmx" in buffer.path
        ):
            return sake.Switcher(self, buffer)
        elif "AuthService/AuthService.asmx" in buffer.path:
            return auth.Switcher(self, buffer)
        elif (
            "/CompetitionService/CompetitionService.asmx" in buffer.path
            or buffer.path == "/ATLAS/SubmissionService/2.0/SubmissionService.asmx"
            or "/AtlasDataServices/GameConfig.asmx" in buffer.path
            or buffer.path == "/ATLAS/DataService/2.0/StatisticsService.svc"
        ):
            return altas.Switcher(self, buffer)
        raise UniSpyException("Unsupported web service")
