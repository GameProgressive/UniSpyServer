import re
from ipaddress import IPv4Address
from threading import Event
from typing import NoReturn

from frontends.gamespy.library.abstractions.connections import ServerParams
from frontends.gamespy.library.configs import CONFIG
from frontends.gamespy.library.exceptions.general import UniSpyException
from frontends.gamespy.protocols.gcdkey.abstractions.handler import CmdHandlerBase
from frontends.gamespy.protocols.gcdkey.contracts.requests import Auth
from frontends.gamespy.protocols.gcdkey.contracts.responses import PacketResponse

from ..contracts.results import PacketResult, Reply


class KeymasterParams(ServerParams):
    """Wake this UDP listener's expiration loop when a proof is outstanding."""

    def __init__(self, param: ServerParams) -> None:
        super().__init__(param.config, param.client_cls, param.logger)
        self.challenge_sent = Event()


class PacketHandler(CmdHandlerBase):
    _result: PacketResult
    _response: PacketResponse

    def _handle_unispy_error(self) -> NoReturn:
        raise UniSpyException("Keymaster backend could not validate request")

    def _get_url(self) -> str:
        return f"{CONFIG.backend.http_url}/GameSpy/GCDKey/PacketHandler"

    def _response_construct(self) -> None:
        if self._result.reply is not None:
            super()._response_construct()

    def _response_send(self) -> None:
        # Duplicate checks can target an existing game server on a different port.
        reply = self._result.reply
        assert reply is not None
        connection = self._client.connection
        if reply.challenge and isinstance(connection.unispy_param, KeymasterParams):
            connection.unispy_param.challenge_sent.set()
        if (str(reply.ip), reply.port) == (
            connection.remote_ip,
            connection.remote_port,
        ):
            super()._response_send()
        else:
            self._response.build()
            connection.handler.request[1].sendto(
                self._response.sending_buffer, (str(reply.ip), reply.port)
            )

    def _handle_exception(self, ex: Exception) -> None:
        if isinstance(ex, UniSpyException) and isinstance(self._request, Auth):
            # Avoid a silent timeout when storage is unavailable.
            self._client.log_warn("Keymaster backend unavailable")
            key_hash = self._request.response[:32].lower()
            if re.fullmatch(r"[a-f0-9]{32}", key_hash):
                conn = self._client.connection
                reply = Reply(
                    ip=IPv4Address(conn.remote_ip),
                    port=conn.remote_port,
                    key_hash=key_hash,
                    session_key=self._request.session_key,
                    error="Invalid authentication",
                )
                self._client.send(PacketResponse(PacketResult(reply=reply)))
            return
        super()._handle_exception(ex)
