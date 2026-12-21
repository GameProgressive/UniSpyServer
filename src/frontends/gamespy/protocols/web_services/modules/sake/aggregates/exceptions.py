import core.contracts.web_services.sake.exceptions as shared
from core.contracts.web_services.sake.exceptions import (
    SakeExceptionValidator as SakeExceptionValidator,
)
from frontends.gamespy.library.exceptions.general import (
    get_exceptions_dict,
)
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.aggregates.exceptions import (
    WebException,
)
from frontends.gamespy.protocols.web_services.aggregates.soap_envelop import (
    SoapEnvelop,
)

from .enums import (
    SakeCode,
)


class SakeException(shared.SakeException, WebException):
    def build(self) -> None:
        command = self.command_name.value
        content = SoapEnvelop(f"{command}Response")
        try:
            code = SakeCode.__members__.get(self.message.upper()) or SakeCode(
                self.message
            )
        except ValueError:
            code = SakeCode.DATABASE_UNAVAILABLE
        content.add(f"{command}Result", code.value)
        body = str(content)
        self.sending_buffer = HttpData(
            path=None,
            body=body,
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "Content-Length": len(body.encode()),
            },
        )


EXCEPTIONS = get_exceptions_dict(__name__)
