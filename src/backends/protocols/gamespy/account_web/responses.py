from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as AccountWebResult


class AccountWebResponse(DataResponse):
    result: AccountWebResult
