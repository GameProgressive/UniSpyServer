from frontends.gamespy.library.abstractions.switcher import SwitcherBase
from frontends.gamespy.protocols.gcdkey.applications.handlers import PacketHandler
from frontends.gamespy.protocols.gcdkey.contracts.requests import PacketRequest


class Switcher(SwitcherBase):
    def _process_raw_request(self) -> None:
        assert isinstance(self._raw_request, bytes)
        try:
            cmd = PacketRequest.gs_parse(self._raw_request)
        except ValueError:
            self._client.log_debug("Discarded malformed GCDKey packet")
            return
        self._requests.append((cmd.command_name, cmd))

    def _create_cmd_handlers(self, name: object, raw_request: object) -> PacketHandler:
        assert isinstance(raw_request, PacketRequest)
        return PacketHandler(self._client, raw_request)
