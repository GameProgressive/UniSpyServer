from datetime import datetime

from backends.library.abstractions.contracts import RequestBase
from backends.library.abstractions.handler_base import HandlerBase
from backends.library.database.pg_orm import Profiles, SubProfiles, Users
from backends.protocols.gamespy import partner
from core.contracts.web_services.altas.statistics import StatisticsResult
from core.contracts.web_services.auth.enums import CommandName as AuthCommand
from core.contracts.web_services.auth.exceptions import (
    InvalidGameId,
    InvalidPasswordException,
)
from core.contracts.web_services.auth.results import (
    CreateUserAccountResult,
    LoginFacebookResult,
    LoginProfileResult,
    LoginPs3CertResult,
    LoginRemoteAuthResult,
    LoginUniqueNickResult,
)
from core.contracts.web_services.direct2game.results import (
    GetPurchaseHistoryResult,
    GetStoreAvailabilityResult,
)
from core.contracts.web_services.results import SubmissionResult
from core.contracts.web_services.sake.results import (
    CreateRecordResult,
    DeleteRecordResult,
    GetMyRecordsResult,
    GetRandomRecordsResult,
    GetRecordCountResult,
    GetRecordLimitResult,
    GetSpecificRecordsResult,
    RateRecordResult,
    SearchForRecordsResult,
    UpdateRecordResult,
)
from core.contracts.web_services.sake_files import TransferResult

from . import data
from .atlas_statistics import statistics
from .requests import (
    CreateRecordRequest,
    CreateUserAccountRequest,
    DeleteRecordRequest,
    GetMyRecordsRequest,
    GetPurchaseHistoryRequest,
    GetRandomRecordsRequest,
    GetRecordCountRequest,
    GetRecordLimitRequest,
    GetSpecificRecordsRequest,
    GetStoreAvailabilityRequest,
    LoginFacebookRequest,
    LoginProfileRequest,
    LoginPs3CertRequest,
    LoginRemoteAuthRequest,
    LoginUniqueNickRequest,
    RateRecordRequest,
    SearchForRecordsRequest,
    StatisticsEnvelope,
    SubmissionRequest,
    TransferRequest,
    UpdateRecordRequest,
)
from .responses import (
    CreateRecordResponse,
    CreateUserAccountResponse,
    DeleteRecordResponse,
    GetMyRecordsResponse,
    GetPurchaseHistoryResponse,
    GetRandomRecordsResponse,
    GetRecordCountResponse,
    GetRecordLimitResponse,
    GetSpecificRecordsResponse,
    GetStoreAvailabilityResponse,
    LoginFacebookResponse,
    LoginProfileResponse,
    LoginPs3CertResponse,
    LoginRemoteAuthResponse,
    LoginUniqueNickResponse,
    RateRecordResponse,
    SearchForRecordsResponse,
    StatisticsResponse,
    SubmissionResponse,
    TransferResponse,
    UpdateRecordResponse,
)
from .sake_files import transfer
from .submission import submit

# region altas

# region auth


class LoginProfileHandler(HandlerBase):
    _request: LoginProfileRequest
    _result: LoginProfileResult
    response: LoginProfileResponse

    def _data_operate(self) -> None:

        req = self._request.data
        self.data = data.authenticate_profile(
            req.nick,
            req.namespace_id,
            req.partner_code,
            req.email,
            req.password,
            req.cdkey,
            self._session,
        )
        if self.data is None:
            raise InvalidPasswordException("Invalid credentials", req.command_name)

    def _result_construct(self) -> None:
        assert self.data is not None
        assert self._request.data.raw_request.headers is not None
        self._result = LoginProfileResult(
            headers=self._request.data.raw_request.headers,
            command_name=self._request.data.command_name,
            session_token=data.issue_session(
                self._session,
                self._request.data.game_id,
                self.data[1],
                self._request.data.issued_token,
            ),
            user_id=self.data[0],
            profile_id=self.data[1],
            profile_nick=self.data[2],
            unique_nick=self.data[3],
            version=self._request.data.version,
            namespace_id=self._request.data.namespace_id,
            partner_code=self._request.data.partner_code,
        )


class LoginPs3CertHandler(HandlerBase):
    _request: LoginPs3CertRequest
    _result: LoginPs3CertResult
    response: LoginPs3CertResponse

    def _data_operate(self) -> None:
        self._result = LoginPs3CertResult(
            command_name=self._request.data.command_name, response_code=7, headers={}
        )


LoginPS3CertHandler = LoginPs3CertHandler


class LoginFacebookHandler(HandlerBase):
    _request: LoginFacebookRequest
    _result: LoginFacebookResult
    response: LoginFacebookResponse

    def _data_operate(self) -> None:
        req = self._request.data
        self._result = LoginFacebookResult(
            command_name=req.command_name,
            response_code=7,
            headers={},
            response_message=(
                "Provider verification is unavailable"
                if req.valid_fields
                else "Invalid Facebook request"
            ),
        )


class LoginRemoteAuthHandler(HandlerBase):
    _request: LoginRemoteAuthRequest
    _result: LoginRemoteAuthResult
    response: LoginRemoteAuthResponse

    def _data_operate(self) -> None:
        req = self._request.data
        game_name = ""
        if (
            req.game_id
            or req.command_name == AuthCommand.LOGIN_REMOTE_AUTH_WITH_GAME_ID
        ):
            game = (
                data.game_by_id(self._session, req.game_id)
                if req.game_id is not None
                else None
            )
            if game is None or game.disabled:
                raise InvalidGameId("Invalid game", req.command_name)
            game_name = game.game_name
        account = partner.with_grant(
            self._session,
            req.auth_token,
            req.challenge,
            game_name,
            req.partner_code,
            req.namespace_id,
        )
        if account is None:
            raise InvalidPasswordException("Invalid credentials", req.command_name)
        user, profile, sub = account
        self._result = LoginRemoteAuthResult(
            headers={},
            command_name=req.command_name,
            session_token=data.issue_session(
                self._session, req.game_id, profile.id, self._request.data.issued_token
            ),
            user_id=user.id,
            profile_id=profile.id,
            profile_nick=profile.nick,
            unique_nick=sub.unique_nick or profile.nick,
            version=req.version,
            namespace_id=sub.namespace_id,
            partner_code=sub.partner_id,
        )


class LoginUniqueNickHandler(HandlerBase):
    _request: LoginUniqueNickRequest
    _result: LoginUniqueNickResult
    response: LoginUniqueNickResponse

    def _data_operate(self) -> None:
        self.data = data.get_info_by_uniquenick(
            uniquenick=self._request.data.uniquenick,
            namespace_id=self._request.data.namespace_id,
            session=self._session,
            password=self._request.data.password,
            partner_id=self._request.data.partner_code,
        )
        if self.data is None:
            raise InvalidPasswordException(
                "Invalid credentials",
                self._request.data.command_name,
            )

    def _result_construct(self) -> None:
        assert self.data is not None
        assert self._request.data.raw_request.headers is not None
        self._result = LoginUniqueNickResult(
            headers=self._request.data.raw_request.headers,
            command_name=self._request.data.command_name,
            session_token=data.issue_session(
                self._session,
                self._request.data.game_id,
                self.data[1],
                self._request.data.issued_token,
            ),
            user_id=self.data[0],
            profile_id=self.data[1],
            profile_nick=self.data[2],
            unique_nick=self.data[3],
            cdkey_hash=self.data[4],
            version=self._request.data.version,
            namespace_id=self._request.data.namespace_id,
            partner_code=self._request.data.partner_code,
        )


class CreateUserAccountHandler(HandlerBase):
    _request: CreateUserAccountRequest
    _result: CreateUserAccountResult
    response: CreateUserAccountResponse

    def _data_operate(self) -> None:
        req = self._request.data
        headers = req.raw_request.headers or {}
        value = next((str(v) for k, v in headers.items() if k.lower() == "gameid"), "")
        game_id = (
            int(value) if value.isascii() and value.isdigit() and len(value) <= 9 else 0
        )
        self.sub_game_id = game_id
        game = data.game_by_id(self._session, game_id)
        if not game or game.disabled:
            raise InvalidGameId("Invalid game", req.command_name)
        if (
            not req.password
            or not req.grant_envelope
            or data.account_taken(
                self._session,
                req.email,
                req.uniquenick,
                req.namespace_id,
                req.partner_code,
            )
        ):
            raise InvalidPasswordException("Account unavailable", req.command_name)
        now = datetime.now()
        self.user = Users(
            email=req.email,
            account_grant=req.password,
            grant_envelope=req.grant_envelope,
            last_ip=self._request.info.client_ip,
            last_online=now,
            created_date=now,
        )
        data.insert(self._session, self.user)
        self.profile = Profiles(user_id=self.user.id, nick=req.nick)
        data.insert(self._session, self.profile)
        data.insert(
            self._session,
            SubProfiles(
                profile_id=self.profile.id,
                unique_nick=req.uniquenick,
                namespace_id=req.namespace_id,
                partner_id=req.partner_code,
                product_id=game_id,
                game_name=game.game_name,
            ),
        )

    def _result_construct(self) -> None:
        assert self._request.data.raw_request.headers
        self._result = CreateUserAccountResult(
            headers=self._request.data.raw_request.headers,
            command_name=self._request.data.command_name,
            session_token=data.issue_session(
                self._session,
                self.sub_game_id,
                self.profile.id,
                self._request.data.issued_token,
            ),
            user_id=self.user.id,
            profile_id=self.profile.id,
            profile_nick=self._request.data.nick,
            unique_nick=self._request.data.uniquenick,
            version=3,
            namespace_id=self._request.data.namespace_id,
            partner_code=self._request.data.partner_code,
        )


# region d2g


class GetPurchaseHistoryHandler(HandlerBase):
    _request: GetPurchaseHistoryRequest
    _result: GetPurchaseHistoryResult
    response: GetPurchaseHistoryResponse

    def _result_construct(self) -> None:
        assert self._request.data.raw_request.headers
        self._result = GetPurchaseHistoryResult(
            headers=self._request.data.raw_request.headers,
            command_name=self._request.data.command_name,
        )


class GetStoreAvailabilityHandler(HandlerBase):
    _request: GetStoreAvailabilityRequest
    _result: GetStoreAvailabilityResult
    response: GetStoreAvailabilityResponse

    def _result_construct(self) -> None:
        assert self._request.data.raw_request.headers is not None
        self._result = GetStoreAvailabilityResult(
            headers=self._request.data.raw_request.headers,
            command_name=self._request.data.command_name,
        )


# region ingamead


class GetTargettedAdHandler(HandlerBase):
    def __init__(self, request: RequestBase) -> None:
        super().__init__(request)
        raise NotImplementedError()


class ReportAdUsageHandler(HandlerBase):
    def __init__(self, request: RequestBase) -> None:
        super().__init__(request)
        raise NotImplementedError()


# region patching and tracking

# region racing

# region sake


class CreateRecordHandler(HandlerBase):
    _request: CreateRecordRequest
    _result: CreateRecordResult
    response: CreateRecordResponse

    def _data_operate(self) -> None:

        self._record_id: int = data.create_records(self._session, self._request.data)

    def _result_construct(self) -> None:
        self._result = CreateRecordResult(
            headers={},
            command_name=self._request.data.command_name,
            login_ticket=self._request.data.login_ticket,
            table_id=self._request.data.table_id,
            record_id=self._record_id,
        )


class UpdateRecordHandler(HandlerBase):
    _request: UpdateRecordRequest
    _result: UpdateRecordResult
    response: UpdateRecordResponse

    def _data_operate(self) -> None:
        self._record_id = data.update_record(self._session, self._request.data)

    def _result_construct(self) -> None:
        self._result = UpdateRecordResult(
            headers={},
            command_name=self._request.data.command_name,
            login_ticket=self._request.data.login_ticket,
            table_id=self._request.data.table_id,
            record_id=self._record_id,
        )


class DeleteRecordHandler(HandlerBase):
    _request: DeleteRecordRequest
    _result: DeleteRecordResult
    response: DeleteRecordResponse

    def _data_operate(self) -> None:
        data.delete_record(self._session, self._request.data)

    def _result_construct(self) -> None:
        self._result = DeleteRecordResult(
            headers={},
            login_ticket=self._request.data.login_ticket,
            command_name=self._request.data.command_name,
        )


class GetMyRecordsHandler(HandlerBase):
    _request: GetMyRecordsRequest
    _result: GetMyRecordsResult
    response: GetMyRecordsResponse

    def _data_operate(self):
        self._data = data.get_my_records(self._session, self._request.data)

    def _result_construct(self) -> None:
        self._result = GetMyRecordsResult(
            headers={},
            command_name=self._request.data.command_name,
            login_ticket=self._request.data.login_ticket,
            records=self._data,
            fields=self._request.data.fields,
        )


class SearchForRecordsHandler(HandlerBase):
    _request: SearchForRecordsRequest
    _result: SearchForRecordsResult
    response: SearchForRecordsResponse

    def _data_operate(self) -> None:
        self._data = data.search_for_record(self._session, self._request.data)

    def _result_construct(self) -> None:
        self._result = SearchForRecordsResult(
            headers={},
            login_ticket=self._request.data.login_ticket,
            command_name=self._request.data.command_name,
            records_list=self._data,
            fields=self._request.data.fields,
        )


class GetRecordCountHandler(HandlerBase):
    _request: GetRecordCountRequest
    _result: GetRecordCountResult
    response: GetRecordCountResponse

    def _data_operate(self) -> None:
        self._count = data.count_for_record(self._session, self._request.data)

    def _result_construct(self) -> None:
        self._result = GetRecordCountResult(
            headers={},
            login_ticket=self._request.data.login_ticket,
            command_name=self._request.data.command_name,
            count=self._count,
        )


class GetSpecificRecordsHandler(HandlerBase):
    _request: GetSpecificRecordsRequest
    _result: GetSpecificRecordsResult
    response: GetSpecificRecordsResponse

    def _data_operate(self) -> None:
        req = self._request.data
        records = data.get_specific_records(self._session, req)
        self._result = GetSpecificRecordsResult(
            headers={},
            command_name=req.command_name,
            login_ticket=req.login_ticket,
            records=records,
            fields=req.fields["string"],
        )


class GetRandomRecordsHandler(HandlerBase):
    _request: GetRandomRecordsRequest
    _result: GetRandomRecordsResult
    response: GetRandomRecordsResponse

    def _data_operate(self) -> None:
        req = self._request.data
        records = data.get_random_records(self._session, req)
        self._result = GetRandomRecordsResult(
            headers={},
            command_name=req.command_name,
            login_ticket=req.login_ticket,
            records=records,
            fields=req.fields,
        )


class GetRecordLimitHandler(HandlerBase):
    _request: GetRecordLimitRequest
    _result: GetRecordLimitResult
    response: GetRecordLimitResponse

    def _data_operate(self) -> None:
        req = self._request.data
        limit, count = data.get_record_limit(self._session, req)
        self._result = GetRecordLimitResult(
            headers={},
            command_name=req.command_name,
            login_ticket=req.login_ticket,
            limit_per_owner=limit,
            num_owned=count,
        )


class RateRecordHandler(HandlerBase):
    _request: RateRecordRequest
    _result: RateRecordResult
    response: RateRecordResponse

    def _data_operate(self) -> None:
        req = self._request.data
        count, average = data.rate_record(self._session, req)
        self._result = RateRecordResult(
            headers={},
            command_name=req.command_name,
            login_ticket=req.login_ticket,
            num_ratings=count,
            average_rating=average,
        )


class TransferHandler(HandlerBase[TransferRequest]):
    _request: TransferRequest
    _result: TransferResult
    response: TransferResponse

    def _data_operate(self) -> None:
        metadata, body = transfer(
            self._session, self._request.data.metadata, self._request.data.payload
        )
        self._result = TransferResult(metadata=metadata, payload=body)


class StatisticsHandler(HandlerBase[StatisticsEnvelope]):
    _request: StatisticsEnvelope
    _result: StatisticsResult
    response: StatisticsResponse

    def _data_operate(self) -> None:
        self._result = statistics(self._request.data, self._session)


class SubmissionHandler(HandlerBase):
    _request: SubmissionRequest
    _result: SubmissionResult
    response: SubmissionResponse

    def _data_operate(self) -> None:
        self._body = submit(self._request, self._session)

    def _result_construct(self) -> None:
        self._result = SubmissionResult(
            body=self._body,
            action=self._request.data.command_name,
            competition="competitionservice/"
            in (self._request.data.raw_request.path or "").lower()
            or self._request.data.command_name == "SubmitReport",
        )


GetPurchaceHistoryHandler = GetPurchaseHistoryHandler
ReportAdUsageRequest = ReportAdUsageHandler
