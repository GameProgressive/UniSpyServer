from backends.library.abstractions.contracts import DataResponse
from core.contracts.electronic_arts import theater_commands as api


class ConnectResponse(DataResponse):
    result: api.ConnectResult


class DisconnectResponse(DataResponse):
    result: api.DisconnectResult


class KeepAliveResponse(DataResponse):
    result: api.KeepAliveResult


class CreateGameResponse(DataResponse):
    result: api.CreateGameResult


class GetGameDataResponse(DataResponse):
    result: api.GetGameDataResult


class UpdateGameResponse(DataResponse):
    result: api.UpdateGameResult


class EnterGameResponse(DataResponse):
    result: api.EnterGameResult


class UpdatePlayerResponse(DataResponse):
    result: api.UpdatePlayerResult


class PlayerEnterResponse(DataResponse):
    result: api.PlayerEnterResult


class PlayerLeaveResponse(DataResponse):
    result: api.PlayerLeaveResult


class EchoResponse(DataResponse):
    result: api.EchoResult


class PingResponse(DataResponse):
    result: api.PingResult


class HandshakeResponse(DataResponse):
    result: api.HandshakeResult


class UserResponse(DataResponse):
    result: api.UserResult
