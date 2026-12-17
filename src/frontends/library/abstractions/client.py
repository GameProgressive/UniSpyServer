import threading
from typing import TYPE_CHECKING, Optional

from core.contracts.http_data import HttpData
from core.exceptions.general import UniSpyException
from core.listener import LogWriter, ServerConfig

from ..recorder import recorder

if TYPE_CHECKING:
    from .connections import ConnectionBase
    from .contracts import ResponseBase
    from .encryption import EncryptBase
    from .handler import CmdHandlerBase
    from .switcher import SwitcherBase


class ClientInfoBase:
    pass


class ClientBase:
    server_config: ServerConfig
    connection: "ConnectionBase"
    logger: LogWriter
    crypto: Optional["EncryptBase"]
    info: "ClientInfoBase"
    is_log_raw: bool
    pool: dict[str, "ClientBase"] = {}
    _lock = threading.Lock()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls._lock = threading.Lock()
        # Older protocol clients still expose their connection pool as client_pool.
        if "pool" not in vars(cls):
            cls.pool = vars(cls).get("client_pool", {})

    def __init__(
        self,
        connection: "ConnectionBase",
        server_config: ServerConfig,
        logger: LogWriter,
    ):
        assert isinstance(server_config, ServerConfig)
        assert isinstance(logger, LogWriter)
        from .connections import ConnectionBase

        assert issubclass(type(connection), ConnectionBase)
        self.server_config = server_config
        self.connection = connection
        self.logger = logger
        self.crypto = None
        self.is_log_raw = False
        self._log_prefix = f"[{self.connection.ip_endpoint}]"

    def on_connected(self) -> None:
        if self.__class__.pool is not None:
            with self._lock:
                self.__class__.pool[self.connection.ip_endpoint] = self
        self.log_debug("client connected")

    def on_disconnected(self) -> None:
        if self.__class__.pool is not None:
            with self._lock:
                if self.__class__.pool.get(self.connection.ip_endpoint) is self:
                    del self.__class__.pool[self.connection.ip_endpoint]
        self.log_debug("client disconnected")

    def _create_switcher(self, buffer: bytes) -> "SwitcherBase":
        raise NotImplementedError("Override on_received or provide a protocol switcher")

    @recorder.capture("received")
    def on_received(self, buffer: bytes) -> None:
        if not isinstance(buffer, bytes):
            raise UniSpyException("buffer type is invalid")

        if self.crypto is not None:
            buffer = self.crypto.decrypt(buffer)
        self.dispatch_frame(buffer)

    @recorder.capture("decoded")
    def dispatch_frame(
        self, buffer: bytes, *, switcher: "SwitcherBase | None" = None
    ) -> object:
        self.log_network_receving(buffer)
        if switcher is None:
            switcher = self._create_switcher(buffer)
        return switcher.handle()

    def decrypt_message(self, buffer: bytes) -> bytes:
        if self.crypto is not None:
            return self.crypto.decrypt(buffer)
        else:
            return buffer

    @recorder.capture("send")
    def send(self, response: "ResponseBase") -> None:
        from .contracts import ResponseBase

        assert response is not None
        assert issubclass(type(response), ResponseBase)
        response.build()
        sending_buffer = response.sending_buffer
        if isinstance(sending_buffer, str):
            buffer = sending_buffer.encode()
        elif isinstance(sending_buffer, (bytes, HttpData)):
            buffer = sending_buffer
        else:
            raise UniSpyException("not supported buffer type")

        recorder.event("built", wire=buffer)
        self.log_network_sending(buffer)
        if self.crypto is not None and isinstance(buffer, bytes):
            buffer = self.crypto.encrypt(buffer)

        self.send_wire(buffer)

    @recorder.capture("write")
    def send_wire(self, buffer: bytes | HttpData) -> None:
        self.connection.send(buffer)
        recorder.event(
            "sent",
            wire=buffer if self.crypto is None else None,
            encrypted=self.crypto is not None,
        )

    def log_debug(self, message: str) -> None:
        self.logger.debug(f"{self._log_prefix}: {message}")

    def log_info(self, message: str) -> None:
        self.logger.info(f"{self._log_prefix}: {message}")

    def log_warn(self, message: str) -> None:
        self.logger.warn(f"{self._log_prefix}: {message}")

    def log_error(self, message: str) -> None:
        self.logger.error(f"{self._log_prefix}: {message}")

    def _log_network(self, direction: str, data: object) -> None:
        # Except for explicit per-protocol opt-in, never log credentials or packets.
        if self.is_log_raw and recorder.config is None:
            self.logger.info(f"{self._log_prefix} [{direction}] {data}")
        else:
            self.logger.debug(f"{self._log_prefix} [{direction}]")

    def log_network_sending(self, data: str | bytes | HttpData) -> None:
        self._log_network("send", data)

    def log_network_broadcast(self, data: object) -> None:
        self._log_network("cast", data)

    def log_network_receving(self, data: object) -> None:
        self._log_network("recv", data)

    def log_network_upload(self, data: object) -> None:
        self._log_network("upload", data)

    def log_network_fetch(self, data: object) -> None:
        self._log_network("fetch", data)

    def log_current_class(self, object: "CmdHandlerBase") -> None:
        self.logger.debug(f"{self._log_prefix} [=>] <{object.__class__.__name__}>")

    @staticmethod
    def websocket_message_callback(message: str) -> None: ...
