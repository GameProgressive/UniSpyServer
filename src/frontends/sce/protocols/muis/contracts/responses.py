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


class GetUniverseInformationResponse(ResponseBase):
    _result: results.GetUniverseInformationResult

    def __init__(self, result: results.GetUniverseInformationResult) -> None:
        assert isinstance(result, results.GetUniverseInformationResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetStatsResponse(ResponseBase):
    _result: results.GetStatsResult

    def __init__(self, result: results.GetStatsResult) -> None:
        assert isinstance(result, results.GetStatsResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class UpdateStatsResponse(ResponseBase):
    _result: results.UpdateStatsResult

    def __init__(self, result: results.UpdateStatsResult) -> None:
        assert isinstance(result, results.UpdateStatsResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetAccountResponse(ResponseBase):
    _result: results.GetAccountResult

    def __init__(self, result: results.GetAccountResult) -> None:
        assert isinstance(result, results.GetAccountResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class FindAccountResponse(ResponseBase):
    _result: results.FindAccountResult

    def __init__(self, result: results.FindAccountResult) -> None:
        assert isinstance(result, results.FindAccountResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetLeaderboardResponse(ResponseBase):
    _result: results.GetLeaderboardResult

    def __init__(self, result: results.GetLeaderboardResult) -> None:
        assert isinstance(result, results.GetLeaderboardResult)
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


class GetClanMembersResponse(ResponseBase):
    _result: results.GetClanMembersResult

    def __init__(self, result: results.GetClanMembersResult) -> None:
        assert isinstance(result, results.GetClanMembersResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class AnnouncementsResponse(ResponseBase):
    _result: results.AnnouncementsResult

    def __init__(self, result: results.AnnouncementsResult) -> None:
        assert isinstance(result, results.AnnouncementsResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class UniverseStatusResponse(ResponseBase):
    _result: results.UniverseStatusResult

    def __init__(self, result: results.UniverseStatusResult) -> None:
        assert isinstance(result, results.UniverseStatusResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class UnknownResourceResponse(ResponseBase):
    _result: results.UnknownResourceResult

    def __init__(self, result: results.UnknownResourceResult) -> None:
        assert isinstance(result, results.UnknownResourceResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
