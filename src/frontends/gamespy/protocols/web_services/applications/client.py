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
from frontends.library.recorder import recorder

from ..aggregates.enums import ServicePath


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
                "loginps3cert",
                "loginfacebook",
                "npticket",
                "certificate",
                "proof",
                "sessionsecret",
                "sessiontoken",
                "loginticket",
                "password",
                "authtoken",
                "secretkey",
            )
        )

    def on_http_request(self, handler: HttpHandler) -> None:
        from .http_routes import HttpSwitcher

        if not HttpSwitcher(self, handler).handle():
            super().on_http_request(handler)

    @recorder.capture("received")
    def on_received(self, buffer: bytes) -> None:
        try:
            switcher = self._create_switcher(buffer)
        except ValueError as exc:
            recorder.error(exc)
            cast(BaseHTTPRequestHandler, self.connection.handler).send_error(400)
            return
        except UniSpyException as exc:
            recorder.error(exc)
            cast(BaseHTTPRequestHandler, self.connection.handler).send_error(404)
            return
        switcher.handle()

    def _create_switcher(self, buffer: bytes | HttpData) -> SwitcherBase:
        from frontends.gamespy.protocols.web_services.modules.atlas.applications import (
            switcher as atlas,
        )
        from frontends.gamespy.protocols.web_services.modules.auth.applications import (
            switcher as auth,
        )
        from frontends.gamespy.protocols.web_services.modules.sake.applications import (
            switcher as sake,
        )

        attachment = None
        if isinstance(buffer, bytes):
            handler = cast(BaseHTTPRequestHandler, self.connection.handler)
            if (
                buffer.startswith(b"\x0c\x20")
                or handler.headers.get("Content-Type", "")
                .partition(";")[0]
                .strip()
                .lower()
                == "application/dime"
            ):
                from frontends.gamespy.protocols.web_services.modules.atlas.dime import (
                    decode,
                )

                if (
                    ServicePath.COMPETITION.lower() not in handler.path.lower()
                    and handler.path != ServicePath.SUBMISSION
                ):
                    raise ValueError("Unexpected DIME route")
                body, attachment = decode(buffer)
            else:
                body = buffer.decode()
            buffer = HttpData(
                path=handler.path, headers=dict(handler.headers), body=body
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
        if ServicePath.SAKE in buffer.path or ServicePath.PUBLIC in buffer.path:
            return sake.Switcher(self, buffer)
        elif ServicePath.AUTH in buffer.path:
            return auth.Switcher(self, buffer)
        elif (
            ServicePath.COMPETITION.lower() in buffer.path.lower()
            or buffer.path == ServicePath.SUBMISSION
            or ServicePath.CONFIG in buffer.path
            or buffer.path == ServicePath.STATISTICS
        ):
            switch = atlas.Switcher(self, buffer)
            switch.attachment = attachment
            return switch
        raise UniSpyException("Unsupported web service")
