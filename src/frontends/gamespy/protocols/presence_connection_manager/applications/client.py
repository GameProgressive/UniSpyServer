import secrets
import string
from contextlib import suppress

from core.contracts.presence_connection_manager.clan import ClanNotice
from frontends.gamespy.library.abstractions.client import ClientBase, ClientInfoBase
from frontends.gamespy.library.abstractions.switcher import SwitcherBase
from frontends.gamespy.library.configs import ServerConfig
from frontends.gamespy.library.log.log_manager import LogWriter
from frontends.gamespy.library.network.tcp_handler import TcpConnection

from ..aggregates.enums import (
    LoginStatus,
    SdkRevisionType,
)
from ..contracts.results import BuddyEvent

LOGIN_TICKET = "0000000000000000000000__"


class ClientInfo(ClientInfoBase):
    quiet_flags: int = 0
    proof_verified: bool = False
    login_ticket: str = ""
    user_id: int
    profile_id: int
    subprofile_id: int
    login_status: LoginStatus
    namespace_id: int
    sdk_revision: list[SdkRevisionType]
    session_key: str

    def __init__(self) -> None:
        super().__init__()
        self.login_status = LoginStatus.CONNECTED
        self.server_challenge = "".join(
            secrets.choice(string.ascii_uppercase) for _ in range(10)
        )


class Client(ClientBase):
    info: ClientInfo
    client_pool: dict[str, "Client"] = {}
    connection: TcpConnection

    def __init__(
        self,
        connection: TcpConnection,
        server_config: ServerConfig,
        logger: LogWriter,
    ):
        super().__init__(connection, server_config, logger)
        self.info = ClientInfo()

    def log_network_upload(self, data: object) -> None:
        super().log_network_upload("[GP request redacted]")

    def log_network_fetch(self, data: object) -> None:
        super().log_network_fetch("[GP result redacted]")

    def log_network_sending(self, data: object) -> None:
        super().log_network_sending("[GP packet redacted]")

    def log_network_receving(self, data: object) -> None:
        super().log_network_receving("[GP packet redacted]")

    def on_connected(self) -> None:
        super().on_connected()
        if self.info.login_status != LoginStatus.CONNECTED:
            self.connection.disconnect()
            self.log_warn(
                "The server challenge has already been sent. Cannot send another login challenge."
            )
        self.info.login_status = LoginStatus.PROCESSING
        buffer = (
            f"\\lc\\1\\challenge\\{self.info.server_challenge}\\id\\1\\final\\".encode(
                "ascii"
            )
        )
        self.log_network_sending(buffer)
        self.connection.send(buffer)

    @staticmethod
    def websocket_message_callback(message: str) -> None:
        notice = ClanNotice.verified(message)
        packet = (
            f"\\bm\\1\\f\\{notice.sender}\\date\\{notice.timestamp}"
            f"\\msg\\{notice.message}\\final\\"
        ).encode("ascii")
        for peer in list(Client.client_pool.values()):
            if (
                peer.info.login_status == LoginStatus.COMPLETED
                and peer.info.proof_verified
                and peer.info.namespace_id == notice.namespace
                and peer.info.profile_id in notice.recipients
            ):
                with suppress(OSError):
                    peer.connection.send(packet)

    @staticmethod
    def deliver(event: BuddyEvent) -> None:
        from ..contracts.responses import SocialNotificationResponse

        packet = SocialNotificationResponse(event)
        packet.build()
        for peer in list(Client.client_pool.values()):
            info = peer.info
            if (
                info.login_status == LoginStatus.COMPLETED
                and info.proof_verified
                and info.namespace_id == event.namespace
                and info.profile_id in event.recipients
            ):
                if event.kind in (2, 4) and info.quiet_flags & 4:
                    continue
                with suppress(OSError):
                    peer.connection.send(packet.sending_buffer.encode())

    def on_disconnected(self) -> None:
        super().on_disconnected()
        if self.info.proof_verified and self.info.login_status == LoginStatus.COMPLETED:
            from ..contracts.requests import LogoutRequest
            from .handlers import LogoutHandler

            request = LogoutRequest.gs_parse(
                f"\\logout\\\\sesskey\\{self.info.subprofile_id}\\final\\"
            )
            LogoutHandler(self, request).handle()

    def _create_switcher(self, buffer: bytes) -> SwitcherBase:
        from .switcher import (
            Switcher,
        )

        return Switcher(self, buffer.decode())
