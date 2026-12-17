from core.exceptions.general import (
    UniSpyExceptionValidator,
    get_exceptions_dict,
)

from ..exceptions import (
    WebException,
)
from .enums import (
    AuthCode,
    CommandName,
)


class AuthExceptionValidator(UniSpyExceptionValidator):
    response_code: AuthCode
    command_name: CommandName


class AuthException(WebException):
    response_code: AuthCode
    command_name: CommandName
    _validator = AuthExceptionValidator

    @classmethod
    def from_dict(cls, data: dict) -> "AuthException":
        fields = cls._validator.model_validate(data).model_dump()
        if cls.__init__ is not AuthException.__init__:
            fields.pop("response_code")
        return cls(**fields)

    def __init__(
        self, message: str, response_code: AuthCode, command_name: CommandName
    ) -> None:
        super().__init__(message)
        self.response_code = response_code
        self.command_name = CommandName(command_name)


class LoginServerInitFailedException(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, AuthCode.SERVER_INIT_FAILED, command_name)


class UserNotFoundException(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, AuthCode.USER_NOT_FOUND, command_name)


class InvalidPasswordException(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, AuthCode.INVALID_PASSWORD, command_name)


class InvalidProfileException(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, AuthCode.INVALID_PROFILE, command_name)


class ParseException(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, AuthCode.PARSE_ERROR, command_name)


class InvalidGameId(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, AuthCode.INVALID_GAMEID, command_name)


class InvalidAccessKey(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, AuthCode.INVALID_GAMEID, command_name)


EXCEPTIONS = get_exceptions_dict(__name__)
