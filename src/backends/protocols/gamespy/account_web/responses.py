from backends.library.abstractions.contracts import DataResponse
from core.contracts.gamespy.account_web_results import AccountWebResult


class AccountWebResponse(DataResponse):
    result: AccountWebResult
