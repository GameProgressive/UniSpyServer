import abc

import core.contracts.web_services.auth.exceptions as shared
from core.contracts.web_services.auth.exceptions import (
    AuthExceptionValidator as AuthExceptionValidator,
)
from frontends.gamespy.library.exceptions.general import (
    get_exceptions_dict,
)
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.aggregations.exceptions import (
    WebException,
)
from frontends.gamespy.protocols.web_services.aggregations.soap_envelop import (
    SoapEnvelop,
)


class AuthException(shared.AuthException, WebException):
    @abc.abstractmethod
    def build(self) -> None:
        xml = SoapEnvelop(f"{self.command_name.value}Result")
        xml.add("responseCode", self.response_code.value)
        self.sending_buffer = HttpData(
            path=None, body=str(xml), headers={"Error": self.message}
        )


class LoginServerInitFailedException(
    shared.LoginServerInitFailedException, AuthException
):
    pass


class UserNotFoundException(shared.UserNotFoundException, AuthException):
    pass


class InvalidPasswordException(shared.InvalidPasswordException, AuthException):
    pass


class InvalidProfileException(shared.InvalidProfileException, AuthException):
    pass


class ParseException(shared.ParseException, AuthException):
    pass


class InvalidGameId(shared.InvalidGameId, AuthException):
    pass


class InvalidAccessKey(shared.InvalidAccessKey, AuthException):
    pass


EXCEPTIONS = get_exceptions_dict(__name__)
