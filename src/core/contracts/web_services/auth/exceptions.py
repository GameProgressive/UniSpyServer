from core.exceptions.general import (
    UniSpyExceptionValidator,
    get_exceptions_dict,
)

from ..exceptions import (
    WebException,
)
from .enums import (
    CommandName,
)


class AuthExceptionValidator(UniSpyExceptionValidator):
    command_name: CommandName


class AuthException(WebException):
    _validator = AuthExceptionValidator

    def __init__(self, message: str, command_name: CommandName):
        super().__init__(message)
        self.command_name = CommandName(command_name)


class LoginServerInitFailedException(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, command_name)


class UserNotFoundException(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, command_name)


class InvalidPasswordException(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, command_name)


class InvalidProfileException(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, command_name)


class ParseException(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, command_name)


class InvalidGameId(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, command_name)


class InvalidAccessKey(AuthException):
    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message, command_name)


EXCEPTIONS = get_exceptions_dict(__name__)
