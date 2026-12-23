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

from ..aggregates.enums import ServicePath


class ClientInfo(ClientInfoBase):
    pass


class Client(HttpClient):
    client_pool: ClassVar[dict[str, "Client"]] = {}

    def __init__(
        self, connection: HttpConnection, server_config: ServerConfig, logger: LogWriter
    ):
        super().__init__(connection, server_config, logger)
        self.info = ClientInfo()

    def on_http_request(self, handler: HttpHandler) -> None:
        from .http_routes import HttpSwitcher

        if not HttpSwitcher(self, handler).handle():
            super().on_http_request(handler)

    def on_received(self, buffer: bytes) -> None:
        try:
            switcher = self._create_switcher(buffer)
        except ValueError:
            cast(BaseHTTPRequestHandler, self.connection.handler).send_error(400)
            return
        except UniSpyException:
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

        dime = None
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
                dime = buffer
                body, attachment = decode(buffer)
            else:
                body = buffer.decode()
            buffer = HttpData(
                path=handler.path, headers=dict(handler.headers), body=body
            )

        if buffer.path is None:
            raise UniSpyException("invalid http request")
        if buffer.path.partition("?")[0].lower() in (
            ServicePath.DIRECT2GAME.lower(),
            ServicePath.COMMERCE.lower(),
        ):
            from ..modules.direct2game.applications.switcher import Switcher

            return Switcher(self, buffer)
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
            switch.dime = dime
            return switch
        raise UniSpyException("Unsupported web service")
