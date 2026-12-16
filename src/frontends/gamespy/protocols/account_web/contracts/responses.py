from ..abstractions.contracts import ResponseBase
from . import results


class AccountWebResponse(ResponseBase):
    model = results.AccountWebResult
