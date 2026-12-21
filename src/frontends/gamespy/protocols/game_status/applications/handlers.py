from ..abstractions.handler import CmdHandlerBase
from ..contracts.requests import (
    AuthGameRequest,
    AuthPlayerRequest,
    GetPlayerDataRequest,
    GetProfileIdRequest,
    NewGameRequest,
    SetPlayerDataRequest,
    UpdateGameRequest,
)
from ..contracts.responses import (
    AuthGameResponse,
    AuthPlayerResponse,
    GetPlayerDataResponse,
    GetProfileIdResponse,
    SetPlayerDataResponse,
)
from ..contracts.results import (
    AuthGameResult,
    AuthPlayerResult,
    GetPlayerDataResult,
    GetProfileIdResult,
    SetPlayerDataResult,
)
from .client import Client


class AuthGameHandler(CmdHandlerBase):
    _request: AuthGameRequest
    _result: AuthGameResult
    _response: AuthGameResponse

    def __init__(self, client: Client, request: AuthGameRequest) -> None:
        assert isinstance(request, AuthGameRequest)
        request.verify_challenge(client.info.challenge)
        super().__init__(client, request)

    def _data_operate(self) -> None:
        super()._data_operate()
        self._client.info.session_key = self._result.session_key
        self._client.info.game_name = self._result.game_name
        self._client.info.is_game_authenticated = True


class AuthPlayerHandler(CmdHandlerBase):
    _request: AuthPlayerRequest
    _result: AuthPlayerResult
    _response: AuthPlayerResponse

    def __init__(self, client: Client, request: AuthPlayerRequest) -> None:
        assert isinstance(request, AuthPlayerRequest)
        super().__init__(client, request)


class GetPlayerDataHandler(CmdHandlerBase):
    _result: GetPlayerDataResult
    _response: GetPlayerDataResponse

    def __init__(self, client: Client, request: GetPlayerDataRequest) -> None:
        assert isinstance(request, GetPlayerDataRequest)
        request.game_name = client.info.game_name or ""
        super().__init__(client, request)

    def _data_operate(self):
        import base64

        super()._data_operate()
        result = self._result
        if result.values is not None:
            result.data = "".join(f"\\{k}\\{v}" for k, v in result.values.items())
        elif result.data.startswith("base64:"):
            result.data = base64.b64decode(result.data[7:], validate=True).decode()
        elif result.data.endswith("=="):
            try:
                result.data = base64.b64decode(result.data, validate=True).decode()
            except ValueError:
                pass


class GetProfileIdHandler(CmdHandlerBase):
    _result: GetProfileIdResult
    _response: GetProfileIdResponse

    def __init__(self, client: Client, request: GetProfileIdRequest) -> None:
        assert isinstance(request, GetProfileIdRequest)
        super().__init__(client, request)


class SnapshotHandler(CmdHandlerBase):
    def _prepare_data(self) -> None:
        info = self._client.info
        if not info.is_game_authenticated or not info.game_name:
            raise ValueError("Game authentication required")
        req = self._request
        if isinstance(req, UpdateGameRequest) and req.fields and not req.connection_id:
            pair = info.offline_challenge
            if pair and pair[0] == req.session_key:
                req.verify_players(pair[1])
        super()._prepare_data()
        if isinstance(req, UpdateGameRequest):
            self._temp_data["data"].update(game_data="", request_dict={})
            fields = self._temp_data["data"].get("fields") or {}
            for key in ("gametypecrc", "mapcrc"):
                if key in fields:
                    n = int(fields[key])
                    if not -(2**31) <= n <= 0xFFFFFFFF:
                        raise ValueError("Invalid CRC")
                    fields[key] = str(n & 0xFFFFFFFF)
        if isinstance(req, (NewGameRequest, UpdateGameRequest)):
            if (
                req.connection_id not in (None, 0)
                and str(req.connection_id) != info.session_key
            ):
                if not isinstance(req, UpdateGameRequest) or not req.is_local_storage:
                    raise ValueError("Game connection mismatch")
            if isinstance(req, NewGameRequest) and req.challenge is not None:
                if (
                    not req.session_key
                    or req.connection_id != 0
                    or int(req.challenge) != int(req.session_key) ^ 0x38F371E6
                ):
                    raise ValueError("Invalid offline challenge")
                info.offline_challenge = (req.session_key, req.challenge)
        self._temp_data["data"].update(
            stream_id=info.stream_id, game_name=info.game_name
        )


class NewGameHandler(SnapshotHandler):
    _request: NewGameRequest

    def __init__(self, client: Client, request: NewGameRequest) -> None:
        assert isinstance(request, NewGameRequest)
        super().__init__(client, request)


class SetPlayerDataHandler(CmdHandlerBase):
    _request: SetPlayerDataRequest
    _result: SetPlayerDataResult
    _response: SetPlayerDataResponse

    def __init__(self, client: Client, request: SetPlayerDataRequest) -> None:
        assert isinstance(request, SetPlayerDataRequest)
        super().__init__(client, request)

    def _prepare_data(self):
        import base64

        super()._prepare_data()
        data = self._temp_data["data"]
        if not self._request.is_key_value:
            data["game_data"] = (
                "base64:" + base64.b64encode(self._request.game_data.encode()).decode()
            )


class UpdateGameHandler(SnapshotHandler):
    """
    old request "\\updgame\\\\sesskey\\%d\\done\\%d\\gamedata\\%s"

    new request "\\updgame\\\\sesskey\\%d\\connid\\%d\\done\\%d\\gamedata\\%s"
    """

    _request: UpdateGameRequest

    def __init__(self, client: Client, request: UpdateGameRequest) -> None:
        assert isinstance(request, UpdateGameRequest)
        super().__init__(client, request)
