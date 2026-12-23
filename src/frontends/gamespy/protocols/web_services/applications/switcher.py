from frontends.gamespy.library.abstractions.handler import CmdHandlerBase
from frontends.gamespy.library.abstractions.switcher import SwitcherBase
from frontends.gamespy.library.network.http_data import HttpData

from ..abstractions.contracts import SoapAction
from .client import Client


class Switcher(SwitcherBase):
    """
    abstract class of web switcher
    """

    dime: bytes | None = None
    _raw_request: HttpData
    _client: Client

    def __init__(self, client: Client, raw_request: HttpData) -> None:
        assert isinstance(raw_request, HttpData)
        super().__init__(client, raw_request)

    def _process_raw_request(self) -> None:
        action = SoapAction.decode(self._raw_request)
        self._requests.append((action.command_name, action))

    def _create_cmd_handlers(
        self, name: str, raw_request: HttpData
    ) -> CmdHandlerBase | None:
        from base64 import b64encode

        from core.configs import CONFIG
        from core.contracts.soap import SoapDebug
        from frontends.library.transport.xml import capture_headers

        if not isinstance(raw_request, SoapAction):
            raise TypeError("Expected a decoded SOAP action")
        snapshot = None
        if CONFIG.frontend.forward_raw_request:
            raw = self._raw_request.model_dump(mode="json")
            raw["query"] = (self._raw_request.path or "").partition("?")[2]
            http = getattr(getattr(self._client, "connection", None), "handler", None)
            method = getattr(http, "command", None)
            raw["method"] = method if isinstance(method, str) else "POST"
            if self.dime is not None:
                raw["dime_base64"] = b64encode(self.dime).decode("ascii")
            snapshot = SoapDebug(
                raw_request=raw, command_name=name, request_dict=raw_request.fields
            ).model_copy(deep=True)
            capture_headers(snapshot, self._client)
        handler = self._dispatch_soap(name, raw_request)
        if handler is not None:
            handler._request.raw_request = self._raw_request
            handler._request.debug_request = snapshot
        return handler

    def _dispatch_soap(
        self, name: str, raw_request: HttpData
    ) -> CmdHandlerBase | None:
        match name:
            # InGameAd services
            case "ReportAdUsage":
                raise NotImplementedError()

            # PatchingAndTracking
            case "Motd":
                raise NotImplementedError()
            case "Vercheck":
                raise NotImplementedError()

            # Racing
            case "GetContestData":
                raise NotImplementedError()
            case "GetFriendRankings":
                raise NotImplementedError()
            case "GetRegionalData":
                raise NotImplementedError()
            case "GetTenAboveRankings":
                raise NotImplementedError()
            case "GetTopTenRankings":
                raise NotImplementedError()
            case "SubmitScores":
                raise NotImplementedError()
            case _:
                self._client.log_error(f"Unknown {name} request received")
                return None
