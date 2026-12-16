import core.contracts.gamespy.account_web_requests as fnt

from ..abstractions.contracts import RequestBase


class AccountWebRequest(RequestBase):
    model = fnt.AccountWebRequest
