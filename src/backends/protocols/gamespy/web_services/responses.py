from backends.library.abstractions.contracts import DataResponse
from core.contracts.base import ResultBase
from core.contracts.web_services.altas.statistics import StatisticsResult
from core.contracts.web_services.auth.results import (
    CreateUserAccountResult,
    LoginProfileResult,
    LoginPs3CertResult,
    LoginRemoteAuthResult,
    LoginUniqueNickResult,
)
from core.contracts.web_services.direct2game.results import (
    GetPurchaseHistoryResult,
)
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
from core.contracts.web_services.sake_files import FileResponse

# region Auth


class LoginProfileResponse(DataResponse):
    result: LoginProfileResult


class LoginPS3CertRepsonse(DataResponse):
    result: LoginPs3CertResult


class LoginRemoteAuthRepsonse(DataResponse):
    result: LoginRemoteAuthResult


class LoginUniqueNickResponse(DataResponse):
    result: LoginUniqueNickResult


class GetPurchaceHistoryResponse(DataResponse):
    result: GetPurchaseHistoryResult


class CreateUserAccountResponse(DataResponse):
    result: CreateUserAccountResult


# class GetTargettedAdResponse(DataResponse):
#     result: GetTargettedAdResult

# region Sake


class CreateRecordResponse(DataResponse):
    result: CreateRecordResult


class UpdateRecordResponse(DataResponse):
    result: UpdateRecordResult


class GetMyRecordsResponse(DataResponse):
    result: GetMyRecordsResult


class SearchForRecordsResponse(DataResponse):
    result: SearchForRecordsResult


class DeleteRecordResponse(DataResponse):
    result: DeleteRecordResult


class GetRecordCountResponse(DataResponse):
    result: GetRecordCountResult


class GetSpecificRecordsResponse(DataResponse):
    result: GetSpecificRecordsResult


class GetRandomRecordsResponse(DataResponse):
    result: GetRandomRecordsResult


class GetRecordLimitResponse(DataResponse):
    result: GetRecordLimitResult


class RateRecordResponse(DataResponse):
    result: RateRecordResult


class TransferResult(ResultBase):
    metadata: FileResponse
    payload: bytes


class TransferResponse(DataResponse):
    result: TransferResult


class StatisticsResponse(DataResponse):
    result: StatisticsResult
