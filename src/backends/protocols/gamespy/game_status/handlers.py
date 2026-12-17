import base64
import hmac
import secrets
from datetime import datetime, timezone

from backends.library.abstractions.contracts import OKResponse
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.game_status.enums import AuthMethod, PersistStorageType
from core.contracts.game_status.exceptions import GSException
from core.contracts.game_status.results import (
    AuthGameResult,
    AuthPlayerResult,
    GetPlayerDataResult,
    GetProfileIdResult,
    SetPlayerDataResult,
    StatisticsResult,
)

from . import data, statsmaster
from .requests import (
    AuthGameRequest,
    AuthPlayerRequest,
    GetPlayerDataRequest,
    GetProfileIdRequest,
    NewGameRequest,
    SetPlayerDataRequest,
    UpdateGameRequest,
)
from .responses import (
    AuthGameResponse,
    AuthPlayerResponse,
    GetPlayerDataResponse,
    GetProfileIdResponse,
    SetPlayerDataResponse,
)


class AuthGameHandler(HandlerBase):
    _request: AuthGameRequest
    _result: AuthGameResult
    response: AuthGameResponse

    def _data_operate(self) -> None:
        req = self._request.data
        game = req.game_name.lower()
        secret = data.game_secret(self._session, game)
        challenge = req.service_challenge
        if not (
            secret
            and req.response
            and req.response.isascii()
            and len(challenge) == 20
            and challenge.isascii()
            and challenge.isdecimal()
            and hmac.compare_digest(
                statsmaster.game_proof(challenge, secret), req.response.lower()
            )
        ):
            raise GSException("Invalid game authentication")
        req.game_name = game
        self.session_key = str(secrets.randbelow(2**31 - 1) + 1)

    def _result_construct(self) -> None:
        self._result = AuthGameResult(
            session_key=self.session_key,
            local_id=self._request.data.local_id,
            game_name=self._request.data.game_name,
        )


class AuthPlayerHandler(HandlerBase):
    _request: AuthPlayerRequest
    _result: AuthPlayerResult
    response: AuthPlayerResponse

    def _data_operate(self):
        match self._request.data.auth_type:
            case AuthMethod.PARTNER_ID_AUTH:
                if self._request.data.auth_token is None:
                    raise GSException("auth tocken is missing")
                self.data = data.get_profile_id_by_token(
                    token=self._request.data.auth_token, session=self._session
                )
            case AuthMethod.PROFILE_ID_AUTH:
                if self._request.data.profile_id is None:
                    raise GSException("profileid is missing")
                self.data = data.get_profile_id_by_profile_id(
                    profile_id=self._request.data.profile_id, session=self._session
                )
            case AuthMethod.CDKEY_AUTH:
                if self._request.data.cdkey_hash is None:
                    raise GSException("cdkey hash is required")
                if self._request.data.nick is None:
                    raise GSException("nick is missing")
                self.data = data.get_profile_id_by_cdkey(
                    cdkey=self._request.data.cdkey_hash,
                    nick_name=self._request.data.nick,
                    session=self._session,
                )
            case _:
                raise GSException("Invalid auth type")

    def _result_construct(self):
        self._result = AuthPlayerResult(
            profile_id=self.data, local_id=self._request.data.local_id
        )


class GetPlayerDataHandler(HandlerBase):
    _request: GetPlayerDataRequest
    _result: GetPlayerDataResult
    response: GetPlayerDataResponse

    def _data_operate(self):
        req = self._request.data
        self.computed = None
        if req.game_name and req.storage_type == PersistStorageType.PUBLIC_READ_ONLY:
            self.computed = statsmaster.persistent(
                self._session, req.game_name, req.profile_id, req.data_index
            )
            if self.computed is not None:
                return
        self.pd = data.get_player_data(
            self._request.data.profile_id,
            self._request.data.storage_type,
            self._request.data.data_index,
            self._session,
        )

    def _result_construct(self):

        if self.computed is not None:
            req = self._request.data
            kv = "".join(
                f"\\{key}\\{value}"
                for key, value in self.computed.items()
                if req.is_get_all_data or key in req.keys
            )
            self._result = GetPlayerDataResult(
                local_id=req.local_id,
                profile_id=req.profile_id,
                data=kv,
                modified=datetime.now(timezone.utc),
            )
            return
        if self.pd is None:
            # we return empty data
            # todo create one in database

            self._result = GetPlayerDataResult(
                local_id=self._request.data.local_id,
                profile_id=self._request.data.profile_id,
                data="",
                modified=datetime.now(),
            )
            return

        assert self.pd is not None
        assert isinstance(self.pd.data, str)
        assert isinstance(self.pd.update_time, datetime)

        if str(self.pd.data).endswith("=="):
            data_formated = base64.b64decode(self.pd.data).decode()
        else:
            data_formated = self.pd.data

        self._result = GetPlayerDataResult(
            local_id=self._request.data.local_id,
            profile_id=self._request.data.profile_id,
            data=data_formated,
            modified=self.pd.update_time,
        )


class GetProfileIdHandler(HandlerBase):
    _request: GetProfileIdRequest
    _result: GetProfileIdResult
    response: GetProfileIdResponse

    def _data_operate(self):
        self.data = data.get_profile_id_by_cdkey(
            cdkey=self._request.data.key_hash,
            nick_name=self._request.data.nick,
            session=self._session,
        )

    def _result_construct(self):
        self._result = GetProfileIdResult(
            profile_id=self.data, local_id=self._request.data.local_id
        )


class NewGameHandler(HandlerBase):
    """
    find game based on the session key, and create a space for the game data
    """

    _request: NewGameRequest
    _result: None
    response: OKResponse

    def _data_operate(self):
        data.save_snapshot(self._session, self._request.data)


class SetPlayerDataHandler(HandlerBase):
    _request: SetPlayerDataRequest
    _result: SetPlayerDataResult
    response: SetPlayerDataResponse

    def _data_operate(self):
        if not self._request.data.is_key_value:
            data_formated = base64.b64encode(
                self._request.data.game_data.encode()
            ).decode()
        else:
            data_formated = self._request.data.game_data

        pd = data.get_player_data(
            self._request.data.profile_id,
            self._request.data.storage_type,
            self._request.data.data_index,
            self._session,
        )
        if pd is not None:
            data.update_player_data(pd, data_formated, self._session)
        else:
            data.create_player_data(
                self._request.data.profile_id,
                self._request.data.storage_type,
                self._request.data.data_index,
                self._request.data.game_data,
                self._session,
            )

    def _result_construct(self) -> None:
        self._result = SetPlayerDataResult(
            local_id=self._request.data.local_id,
            profile_id=self._request.data.profile_id,
            modified=datetime.now(),
        )


class UpdateGameHandler(HandlerBase):
    _request: UpdateGameRequest
    _result: None
    response: OKResponse

    def _data_operate(self) -> None:
        data.save_snapshot(self._session, self._request.data)


from .requests import StatisticsRequestEnvelope
from .responses import StatisticsResponse
from .statsmaster import render


class StatisticsHandler(HandlerBase[StatisticsRequestEnvelope]):
    _request: StatisticsRequestEnvelope
    _result: StatisticsResult
    response: StatisticsResponse

    def _data_operate(self) -> None:
        self._result = StatisticsResult(
            text=render(
                self._session,
                self._request.data.game,
                self._request.data.page,
                self._request.data.pid,
            )
        )
