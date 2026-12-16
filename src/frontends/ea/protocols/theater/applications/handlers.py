from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ConnectHandler(CmdHandlerBase):
    request_type = requests.ConnectRequest
    response_type = responses.ConnectResponse
    _result: results.ConnectResult


class DisconnectHandler(CmdHandlerBase):
    request_type = requests.DisconnectRequest
    response_type = responses.DisconnectResponse
    _result: results.DisconnectResult


class KeepAliveHandler(CmdHandlerBase):
    request_type = requests.KeepAliveRequest
    response_type = responses.KeepAliveResponse
    _result: results.KeepAliveResult


class CreateGameHandler(CmdHandlerBase):
    request_type = requests.CreateGameRequest
    response_type = responses.CreateGameResponse
    _result: results.CreateGameResult


class GetGameDataHandler(CmdHandlerBase):
    request_type = requests.GetGameDataRequest
    response_type = responses.GetGameDataResponse
    _result: results.GetGameDataResult


class UpdateGameHandler(CmdHandlerBase):
    request_type = requests.UpdateGameRequest
    response_type = responses.UpdateGameResponse
    _result: results.UpdateGameResult


class EnterGameHandler(CmdHandlerBase):
    request_type = requests.EnterGameRequest
    response_type = responses.EnterGameResponse
    _result: results.EnterGameResult


class UpdatePlayerHandler(CmdHandlerBase):
    request_type = requests.UpdatePlayerRequest
    response_type = responses.UpdatePlayerResponse
    _result: results.UpdatePlayerResult


class PlayerEnterHandler(CmdHandlerBase):
    request_type = requests.PlayerEnterRequest
    response_type = responses.PlayerEnterResponse
    _result: results.PlayerEnterResult


class PlayerLeaveHandler(CmdHandlerBase):
    request_type = requests.PlayerLeaveRequest
    response_type = responses.PlayerLeaveResponse
    _result: results.PlayerLeaveResult


class EchoHandler(CmdHandlerBase):
    request_type = requests.EchoRequest
    response_type = responses.EchoResponse
    _result: results.EchoResult


class PingHandler(CmdHandlerBase):
    request_type = requests.PingRequest
    response_type = responses.PingResponse
    _result: results.PingResult


class HandshakeHandler(CmdHandlerBase):
    request_type = requests.HandshakeRequest
    response_type = responses.HandshakeResponse
    _result: results.HandshakeResult


class UserHandler(CmdHandlerBase):
    request_type = requests.UserRequest
    response_type = responses.UserResponse
    _result: results.UserResult
