import core.contracts.web_services.direct2game.base as shared
import frontends.gamespy.protocols.web_services.abstractions.contracts as lib
from core.contracts.web_services.direct2game.base import NAMESPACE as NAMESPACE
from core.contracts.web_services.direct2game.base import ResultBase as ResultBase
from frontends.gamespy.protocols.web_services.aggregations.soap_envelop import (
    SoapEnvelop,
)


class RequestBase(shared.RequestBase, lib.RequestBase):
    pass


class ResponseBase(lib.ResponseBase):
    _content: SoapEnvelop
