from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ConnectHandler(CmdHandlerBase):
    _request: requests.ConnectRequest
    _response: responses.ConnectResponse
    _result: results.ConnectResult


class DisconnectHandler(CmdHandlerBase):
    _request: requests.DisconnectRequest
    _response: responses.DisconnectResponse
    _result: results.DisconnectResult


class KeepAliveHandler(CmdHandlerBase):
    _request: requests.KeepAliveRequest
    _response: responses.KeepAliveResponse
    _result: results.KeepAliveResult


class CreateGameHandler(CmdHandlerBase):
    _request: requests.CreateGameRequest
    _response: responses.CreateGameResponse
    _result: results.CreateGameResult

    def _data_operate(self):
        import secrets
        from base64 import b64encode

        fields = self.fields["attributes"]
        supplied = {
            k.upper(): fields.pop(k)
            for k in list(fields)
            if k.upper() in {"EKEY", "SECRET"}
        }
        fields["EKEY"] = b64encode(secrets.token_bytes(16)).decode()
        secret = supplied.get("SECRET", "")
        if len(secret) >= 2 and secret[0] == secret[-1] == '"':
            secret = secret[1:-1]
        fields["SECRET"] = secret.strip() or b64encode(secrets.token_bytes(64)).decode()
        from frontends.electronic_arts.library.frames import check_theater_fields

        check_theater_fields(fields)
        super()._data_operate()


class GetGameDataHandler(CmdHandlerBase):
    _request: requests.GetGameDataRequest
    _response: responses.GetGameDataResponse
    _result: results.GetGameDataResult


class UpdateGameHandler(CmdHandlerBase):
    _request: requests.UpdateGameRequest
    _response: responses.UpdateGameResponse
    _result: results.UpdateGameResult


class EnterGameHandler(CmdHandlerBase):
    _request: requests.EnterGameRequest
    _response: responses.EnterGameResponse
    _result: results.EnterGameResult


class UpdatePlayerHandler(CmdHandlerBase):
    _request: requests.UpdatePlayerRequest
    _response: responses.UpdatePlayerResponse
    _result: results.UpdatePlayerResult


class PlayerEnterHandler(CmdHandlerBase):
    _request: requests.PlayerEnterRequest
    _response: responses.PlayerEnterResponse
    _result: results.PlayerEnterResult


class PlayerLeaveHandler(CmdHandlerBase):
    _request: requests.PlayerLeaveRequest
    _response: responses.PlayerLeaveResponse
    _result: results.PlayerLeaveResult


class EchoHandler(CmdHandlerBase):
    _request: requests.EchoRequest
    _response: responses.EchoResponse
    _result: results.EchoResult


class PingHandler(CmdHandlerBase):
    _request: requests.PingRequest
    _response: responses.PingResponse
    _result: results.PingResult


class HandshakeHandler(CmdHandlerBase):
    _request: requests.HandshakeRequest
    _response: responses.HandshakeResponse
    _result: results.HandshakeResult


class UserHandler(CmdHandlerBase):
    _request: requests.UserRequest
    _response: responses.UserResponse
    _result: results.UserResult
