from core.contracts.web_services.exceptions import (
    WebException,
)
from core.contracts.web_services.sake.enums import (
    CommandName,
)
from core.exceptions.general import (
    UniSpyExceptionValidator,
    get_exceptions_dict,
)


class SakeExceptionValidator(UniSpyExceptionValidator):
    command_name: CommandName


class SakeException(WebException):
    """
    sake exception will send error in http header
    """

    command_name: CommandName
    _validator = SakeExceptionValidator

    def __init__(self, message: str, command_name: CommandName) -> None:
        super().__init__(message)
        self.command_name = command_name


EXCEPTIONS = get_exceptions_dict(__name__)
