from typing import TYPE_CHECKING

import core.contracts.web_services.sake.exceptions as shared
from core.contracts.web_services.sake.exceptions import (
    SakeExceptionValidator as SakeExceptionValidator,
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
from frontends.gamespy.protocols.web_services.modules.sake.aggregates.enums import (
    SakeCode,
)

if TYPE_CHECKING:
    pass


class SakeException(shared.SakeException, WebException):
    def build(self) -> None:
        content = SoapEnvelop(f"{self.command_name}Response")
        content.add(f"{self.command_name}Result", SakeCode.DATABASE_UNAVAILABLE.value)
        self.sending_buffer = HttpData(
            path=None, body=str(content), headers={"Error": self.message}
        )


EXCEPTIONS = get_exceptions_dict(__name__)
