"""EA Crysis 2 PC telemetry and downloadable webdata."""

from sqlalchemy.orm import Session

import core.contracts.electronic_arts.crysis_2_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.electronic_arts.crysis_2_results import Crysis2Result

from . import telemetry, webdata
from .requests import Crysis2Request
from .responses import Crysis2Response


class Crysis2Handler(HandlerBase[Crysis2Request]):
    _request: Crysis2Request
    _result: Crysis2Result
    response: Crysis2Response

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.Crysis2Request) -> Crysis2Result:
        if request.operation == "upload":
            return telemetry.store(db, request)
        return webdata.download(
            db,
            request.resource,
            request.alternative,
            request.allow_fallback,
            request.use_overrides,
        )
