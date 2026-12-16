import core.contracts.web_services.direct2game.base as shared
from core.contracts.web_services.direct2game.base import NAMESPACE as NAMESPACE
from core.contracts.web_services.direct2game.base import ResultBase as ResultBase
from frontends.gamespy.protocols.web_services.abstractions import contracts as lib
from frontends.gamespy.protocols.web_services.aggregates.soap_envelop import (
    SoapEnvelop,
)


class RequestBase(shared.RequestBase, lib.RequestBase):
    pass


class ResponseBase(lib.ResponseBase):
    _content: SoapEnvelop
