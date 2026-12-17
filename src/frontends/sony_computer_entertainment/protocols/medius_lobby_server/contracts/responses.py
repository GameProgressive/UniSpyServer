from ..abstractions.contracts import ResponseBase
from . import results


class ConnectResponse(ResponseBase):
    _result: results.ConnectResult

    def __init__(self, result: results.ConnectResult) -> None:
        assert isinstance(result, results.ConnectResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class DisconnectResponse(ResponseBase):
    _result: results.DisconnectResult

    def __init__(self, result: results.DisconnectResult) -> None:
        assert isinstance(result, results.DisconnectResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class KeepAliveResponse(ResponseBase):
    _result: results.KeepAliveResult

    def __init__(self, result: results.KeepAliveResult) -> None:
        assert isinstance(result, results.KeepAliveResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class AuthorizeResponse(ResponseBase):
    _result: results.AuthorizeResult

    def __init__(self, result: results.AuthorizeResult) -> None:
        assert isinstance(result, results.AuthorizeResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class EchoResponse(ResponseBase):
    _result: results.EchoResult

    def __init__(self, result: results.EchoResult) -> None:
        assert isinstance(result, results.EchoResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class EndSessionResponse(ResponseBase):
    _result: results.EndSessionResult

    def __init__(self, result: results.EndSessionResult) -> None:
        assert isinstance(result, results.EndSessionResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class LogoutResponse(ResponseBase):
    _result: results.LogoutResult

    def __init__(self, result: results.LogoutResult) -> None:
        assert isinstance(result, results.LogoutResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ChatResponse(ResponseBase):
    _result: results.ChatResult

    def __init__(self, result: results.ChatResult) -> None:
        assert isinstance(result, results.ChatResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ListChannelsResponse(ResponseBase):
    _result: results.ListChannelsResult

    def __init__(self, result: results.ListChannelsResult) -> None:
        assert isinstance(result, results.ListChannelsResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ListChannelsExtraResponse(ResponseBase):
    _result: results.ListChannelsExtraResult

    def __init__(self, result: results.ListChannelsExtraResult) -> None:
        assert isinstance(result, results.ListChannelsExtraResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class JoinChannelResponse(ResponseBase):
    _result: results.JoinChannelResult

    def __init__(self, result: results.JoinChannelResult) -> None:
        assert isinstance(result, results.JoinChannelResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ListPlayersResponse(ResponseBase):
    _result: results.ListPlayersResult

    def __init__(self, result: results.ListPlayersResult) -> None:
        assert isinstance(result, results.ListPlayersResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ListPlayersExtraResponse(ResponseBase):
    _result: results.ListPlayersExtraResult

    def __init__(self, result: results.ListPlayersExtraResult) -> None:
        assert isinstance(result, results.ListPlayersExtraResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class CreateGameResponse(ResponseBase):
    _result: results.CreateGameResult

    def __init__(self, result: results.CreateGameResult) -> None:
        assert isinstance(result, results.CreateGameResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class JoinGameResponse(ResponseBase):
    _result: results.JoinGameResult

    def __init__(self, result: results.JoinGameResult) -> None:
        assert isinstance(result, results.JoinGameResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ReportGameResponse(ResponseBase):
    _result: results.ReportGameResult

    def __init__(self, result: results.ReportGameResult) -> None:
        assert isinstance(result, results.ReportGameResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ListGamesResponse(ResponseBase):
    _result: results.ListGamesResult

    def __init__(self, result: results.ListGamesResult) -> None:
        assert isinstance(result, results.ListGamesResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ListGamesExtraResponse(ResponseBase):
    _result: results.ListGamesExtraResult

    def __init__(self, result: results.ListGamesExtraResult) -> None:
        assert isinstance(result, results.ListGamesExtraResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class CreateClanResponse(ResponseBase):
    _result: results.CreateClanResult

    def __init__(self, result: results.CreateClanResult) -> None:
        assert isinstance(result, results.CreateClanResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetMyClanResponse(ResponseBase):
    _result: results.GetMyClanResult

    def __init__(self, result: results.GetMyClanResult) -> None:
        assert isinstance(result, results.GetMyClanResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetClanResponse(ResponseBase):
    _result: results.GetClanResult

    def __init__(self, result: results.GetClanResult) -> None:
        assert isinstance(result, results.GetClanResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetPlayerResponse(ResponseBase):
    _result: results.GetPlayerResult

    def __init__(self, result: results.GetPlayerResult) -> None:
        assert isinstance(result, results.GetPlayerResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ServerVersionResponse(ResponseBase):
    _result: results.ServerVersionResult

    def __init__(self, result: results.ServerVersionResult) -> None:
        assert isinstance(result, results.ServerVersionResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class LocationsResponse(ResponseBase):
    _result: results.LocationsResult

    def __init__(self, result: results.LocationsResult) -> None:
        assert isinstance(result, results.LocationsResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetPolicyResponse(ResponseBase):
    _result: results.GetPolicyResult

    def __init__(self, result: results.GetPolicyResult) -> None:
        assert isinstance(result, results.GetPolicyResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class FilterTextResponse(ResponseBase):
    _result: results.FilterTextResult

    def __init__(self, result: results.FilterTextResult) -> None:
        assert isinstance(result, results.FilterTextResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory8E01Response(ResponseBase):
    _result: results.Directory8E01Result

    def __init__(self, result: results.Directory8E01Result) -> None:
        assert isinstance(result, results.Directory8E01Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory9601Response(ResponseBase):
    _result: results.Directory9601Result

    def __init__(self, result: results.Directory9601Result) -> None:
        assert isinstance(result, results.Directory9601Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory1101Response(ResponseBase):
    _result: results.Directory1101Result

    def __init__(self, result: results.Directory1101Result) -> None:
        assert isinstance(result, results.Directory1101Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory0B04Response(ResponseBase):
    _result: results.Directory0B04Result

    def __init__(self, result: results.Directory0B04Result) -> None:
        assert isinstance(result, results.Directory0B04Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory5001Response(ResponseBase):
    _result: results.Directory5001Result

    def __init__(self, result: results.Directory5001Result) -> None:
        assert isinstance(result, results.Directory5001Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory4E01Response(ResponseBase):
    _result: results.Directory4E01Result

    def __init__(self, result: results.Directory4E01Result) -> None:
        assert isinstance(result, results.Directory4E01Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class DirectoryD601Response(ResponseBase):
    _result: results.DirectoryD601Result

    def __init__(self, result: results.DirectoryD601Result) -> None:
        assert isinstance(result, results.DirectoryD601Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory0F04Response(ResponseBase):
    _result: results.Directory0F04Result

    def __init__(self, result: results.Directory0F04Result) -> None:
        assert isinstance(result, results.Directory0F04Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory6401Response(ResponseBase):
    _result: results.Directory6401Result

    def __init__(self, result: results.Directory6401Result) -> None:
        assert isinstance(result, results.Directory6401Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory7A01Response(ResponseBase):
    _result: results.Directory7A01Result

    def __init__(self, result: results.Directory7A01Result) -> None:
        assert isinstance(result, results.Directory7A01Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory7E01Response(ResponseBase):
    _result: results.Directory7E01Result

    def __init__(self, result: results.Directory7E01Result) -> None:
        assert isinstance(result, results.Directory7E01Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory4C01Response(ResponseBase):
    _result: results.Directory4C01Result

    def __init__(self, result: results.Directory4C01Result) -> None:
        assert isinstance(result, results.Directory4C01Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class DirectoryD201Response(ResponseBase):
    _result: results.DirectoryD201Result

    def __init__(self, result: results.DirectoryD201Result) -> None:
        assert isinstance(result, results.DirectoryD201Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory0D04Response(ResponseBase):
    _result: results.Directory0D04Result

    def __init__(self, result: results.Directory0D04Result) -> None:
        assert isinstance(result, results.Directory0D04Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class DirectoryF101Response(ResponseBase):
    _result: results.DirectoryF101Result

    def __init__(self, result: results.DirectoryF101Result) -> None:
        assert isinstance(result, results.DirectoryF101Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class Directory1204Response(ResponseBase):
    _result: results.Directory1204Result

    def __init__(self, result: results.Directory1204Result) -> None:
        assert isinstance(result, results.Directory1204Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
