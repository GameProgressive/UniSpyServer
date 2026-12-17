"""EA Crysis 2 PC telemetry and downloadable webdata."""

from urllib.parse import unquote

from sqlalchemy.orm import Session

import core.contracts.electronic_arts.crysis_2_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.electronic_arts.crysis_2_results import Crysis2Result

from . import telemetry, webdata
from .requests import Crysis2Request
from .responses import Crysis2Response

_WEB = "/webdata/pc/"


class Crysis2Handler(HandlerBase[Crysis2Request]):
    _request: Crysis2Request
    _result: Crysis2Result
    response: Crysis2Response

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.Crysis2Request) -> Crysis2Result:
        if request.path in telemetry.UPLOAD_PATHS:
            if request.method != "POST":
                return Crysis2Result(status=405)
            return telemetry.store(db, request)
        if request.path.startswith(_WEB):
            if request.method not in ("GET", "HEAD"):
                return Crysis2Result(status=405)
            return webdata.download(db, unquote(request.path[len(_WEB) :]))
        return Crysis2Result(status=404)
