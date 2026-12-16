import backends.library.abstractions.contracts as lib
import core.contracts.gamespy.account_web_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.AccountWebRequest


class AccountWebRequest(RequestBase):
    data: fnt.AccountWebRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
