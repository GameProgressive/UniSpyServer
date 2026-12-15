from core.contracts.http_data import HttpData
import core.contracts.web_services.exceptions as shared
from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.library.exceptions.general import (
    UniSpyException,
    get_exceptions_dict,
)


class WebException(shared.WebException, UniSpyException, ResponseBase):
    sending_buffer: HttpData


EXCEPTIONS = get_exceptions_dict(__name__)
