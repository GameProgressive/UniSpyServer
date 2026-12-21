import threading
from uuid import UUID

from core.contracts.chat.messages import (
    KickNotification,
    KillNotification,
    PrivateNotification,
    chat_event,
)
from core.contracts.chat.results import KickResult
from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.library.abstractions.switcher import SwitcherBase
from frontends.gamespy.library.configs import ServerConfig
from frontends.gamespy.library.log.log_manager import LogWriter
from frontends.gamespy.library.network.tcp_handler import TcpConnection
from frontends.gamespy.library.network.websocket_brocker import WebSocketListener
from frontends.library.abstractions.contracts import ResponseBase

from ..abstractions.contracts import (
    SERVER_DOMAIN,
)


class ClientInfo:
    joined_channels: list[str]
    nick_name: str | None
    gamename: str | None
    user_name: str | None
    websocket_token: str

    def __init__(self) -> None:
        self.joined_channels = []
        self.nick_name = None
        self.gamename = None
        self.user_name = None
        self.uniquenick: str | None = None
        self.operator_id: int | None = None
        self.login_profile_id: int | None = None

    @property
    def irc_prefix(self) -> str:
        assert self.nick_name
        assert self.user_name
        return f"{self.nick_name}!{self.user_name}@{SERVER_DOMAIN}"


class Client(ClientBase):
    info: ClientInfo
    connection: TcpConnection
    brocker: WebSocketListener
    pool: dict[str, "Client"] = {}
    channel_pool: dict[str, dict[str, "Client"]] = {}
    _channels_lock = threading.RLock()

    def __init__(
        self, connection: TcpConnection, server_config: ServerConfig, logger: LogWriter
    ):
        super().__init__(connection, server_config, logger)
        self.info = ClientInfo()
        self.quit_received = False
        self._send_lock = threading.Lock()

    def send(self, response: ResponseBase) -> None:
        # Broker notifications and command replies share a stream cipher.
        with self._send_lock:
            super().send(response)

    def _create_switcher(self, buffer: bytes) -> SwitcherBase:
        from .switcher import Switcher

        switcher = Switcher(self, buffer.decode())
        return switcher

    def on_disconnected(self) -> None:
        try:
            self._quit()
        finally:
            super().on_disconnected()

    def _quit(self) -> None:
        if self.quit_received:
            return
        from ..contracts.requests import QuitRequest
        from .handlers import QuitHandler

        req = QuitRequest.gs_parse("QUIT :disconnected\r\n")
        h = QuitHandler(self, req)
        h.handle()
        for name in tuple(self.info.joined_channels):
            self.leave_channel(name)

    def _authorized_recipient(self):
        from core.configs import CONFIG

        if CONFIG.frontend.deployment != "shared":
            return True
        from frontends.library.network.backend_client import backend
        from frontends.library.network.traffic import traffic_client
        from core.exceptions.general import UniSpyException

        generation, credentials = self.player_context.snapshot()
        if not credentials:
            return False
        try:
            with traffic_client(self):
                response = backend.post(
                    CONFIG.frontend.backend.http_url + "/identity/player-check",
                    json={
                        "info": {"server_id": str(self.server_config.server_id)},
                        "data": {},
                    },
                    timeout=(1, 2),
                )
            return (
                response.status_code == 200
                and generation == self.player_context.snapshot()[0]
            )
        except UniSpyException:
            return False

    @staticmethod
    def websocket_message_callback(message: str) -> None:
        event = chat_event.validate_json(message)
        if isinstance(event, KillNotification):
            with Client._lock:
                target = Client.pool.get(event.recipient_endpoint)
            if (
                target
                and target.server_config.server_id == event.recipient_server
                and target.info.nick_name == event.nick
                and target._authorized_recipient()
            ):
                # Wake the thread blocked in recv before closing from another connection.
                from contextlib import suppress
                from socket import SHUT_RDWR

                with suppress(OSError):
                    target.connection.handler.request.shutdown(SHUT_RDWR)
                target.connection.disconnect()
            return
        if isinstance(event, PrivateNotification):
            from ..contracts.responses import (
                PrivateResponse,
            )

            with Client._lock:
                peer = Client.pool.get(event.recipient_endpoint)
            if (
                peer is not None
                and peer.server_config.server_id == event.recipient_server
                and peer.info.nick_name == event.message.target_name
                and peer._authorized_recipient()
            ):
                try:
                    peer.send(PrivateResponse(event.message))
                except OSError:
                    peer.log_warn("Peer disconnected during PRIVMSG")
            return
        if isinstance(event, KickNotification):
            Client.notify_kick(event.message, set(event.recipient_servers))
            return
        with Client._channels_lock:
            peers = list(
                Client.channel_pool.get(event.message.target_name, {}).values()
            )
        for peer in peers:
            if (
                event.message.exclude_endpoint == peer.connection.ip_endpoint
                and event.sender_server_id == peer.server_config.server_id
            ):
                continue
            if not peer._authorized_recipient():
                continue
            peer.log_network_broadcast(event.message.message)
            try:
                with peer._send_lock:
                    packet = event.message.message.encode()
                    peer.connection.send(
                        peer.crypto.encrypt(packet) if peer.crypto else packet
                    )
            except OSError:
                peer.log_warn("Peer disconnected during channel notification")

    @classmethod
    def notify_kick(cls, result: KickResult, server_ids: set[UUID]) -> None:
        from ..contracts.responses import KickResponse

        # Snapshot recipients before detaching the target. Never hold the
        # membership lock while sending to sockets.
        with cls._channels_lock:
            peers = [
                peer
                for peer in cls.channel_pool.get(result.channel_name, {}).values()
                if peer.server_config.server_id in server_ids
            ]
            for peer in peers:
                if peer.info.nick_name == result.kickee_nick_name:
                    peer.leave_channel(result.channel_name)

        for peer in peers:
            try:
                if peer._authorized_recipient():
                    peer.send(KickResponse(result))
            except OSError:
                peer.log_warn("Peer disconnected during KICK")

    def join_channel(self, channel_name: str) -> None:
        with self._channels_lock:
            clients = self.channel_pool.setdefault(channel_name, {})
            clients[self.connection.ip_endpoint] = self
            if channel_name not in self.info.joined_channels:
                self.info.joined_channels.append(channel_name)

    def leave_channel(self, channel_name: str) -> None:
        with self._channels_lock:
            if channel_name in self.info.joined_channels:
                self.info.joined_channels.remove(channel_name)
            clients = self.channel_pool.get(channel_name)
            if clients and clients.get(self.connection.ip_endpoint) is self:
                del clients[self.connection.ip_endpoint]
                if not clients:
                    del self.channel_pool[channel_name]
