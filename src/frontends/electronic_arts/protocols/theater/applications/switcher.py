from core.contracts.electronic_arts import theater_commands
from core.contracts.routes import EA_THEATER
from frontends.library.transport.dispatch import OperationSwitcher

from ..abstractions.contracts import RequestBase
from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from ..contracts.routing import identify
from . import handlers


class Switcher(OperationSwitcher):
    identify = staticmethod(identify)
    api = theater_commands
    prefix = EA_THEATER
    listener = staticmethod(RequestBase.listener)
    protocol_error = ProtocolError
    handlers = {
        CommandName.CONNECT: handlers.ConnectHandler,
        CommandName.DISCONNECT: handlers.DisconnectHandler,
        CommandName.KEEPALIVE: handlers.KeepAliveHandler,
        CommandName.CREATEGAME: handlers.CreateGameHandler,
        CommandName.GETGAMEDATA: handlers.GetGameDataHandler,
        CommandName.UPDATEGAME: handlers.UpdateGameHandler,
        CommandName.ENTERGAME: handlers.EnterGameHandler,
        CommandName.UPDATEPLAYER: handlers.UpdatePlayerHandler,
        CommandName.PLAYERENTER: handlers.PlayerEnterHandler,
        CommandName.PLAYERLEAVE: handlers.PlayerLeaveHandler,
        CommandName.ECHO: handlers.EchoHandler,
        CommandName.PING: handlers.PingHandler,
        CommandName.HANDSHAKE: handlers.HandshakeHandler,
        CommandName.USER: handlers.UserHandler,
    }

    def decode_command(self, operation, command):
        fields = dict(command.frame.fields) if command.frame else {}
        fields.pop("TID", None)
        raw = fields.pop("GID", "")
        gid = 0
        pid = ""
        if operation in {
            "GetGameData",
            "UpdateGame",
            "EnterGame",
            "UpdatePlayer",
            "PlayerEnter",
            "PlayerLeave",
        }:
            if (
                not raw.isascii()
                or not raw.isdecimal()
                or len(raw) > 19
                or int(raw) >= 2**63
            ):
                raise self.protocol_error("Invalid game ID")
            gid = int(raw)
            pid = next(
                (
                    fields[k]
                    for k in ("PID", "UID", "R-UID", "R-U-accid", "CID", "NAME")
                    if fields.get(k, "").strip()
                ),
                "",
            )
        if operation == "CreateGame":
            fields.setdefault("LID", "1")
            fields.setdefault("AP", "0")
            fields.setdefault("QUEUE-LENGTH", "0")
        elif operation == "UpdateGame":
            fields.pop("IP", None)
        elif operation == "User":
            from core.configs import CONFIG

            fields = (
                {"LKEY": fields.get("LKEY", fields.get("lkey", ""))}
                if CONFIG.frontend.deployment == "shared"
                else {}
            )
        elif operation not in {
            "EnterGame",
            "UpdatePlayer",
            "PlayerEnter",
            "PlayerLeave",
        }:
            fields = {}
        return self.api.Command(
            operation=operation, game_id=gid, player_id=pid, attributes=fields
        )

    def _process_raw_request(self):
        name, packet = self.name, self.packet
        from frontends.electronic_arts.library.frames import dispatch

        return dispatch(name, packet, self)
