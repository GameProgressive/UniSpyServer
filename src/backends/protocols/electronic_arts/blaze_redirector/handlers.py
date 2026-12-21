"""Blaze Redirector component 5, GetServerInstance command 1."""

from sqlalchemy.orm import Session

import core.contracts.electronic_arts.blaze_redirector_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.electronic_arts.blaze_redirector_results import (
    BlazeRedirectorResult,
)

from .data import destination
from .requests import BlazeRedirectorRequest
from .responses import BlazeRedirectorResponse


class BlazeRedirectorHandler(HandlerBase[BlazeRedirectorRequest]):
    _request: BlazeRedirectorRequest
    _result: BlazeRedirectorResult
    response: BlazeRedirectorResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(
        self, db: Session, request: fnt.BlazeRedirectorRequest
    ) -> BlazeRedirectorResult:
        if request.method in ("OPEN", "CLOSE"):
            return BlazeRedirectorResult()
        if request.method != "TCP":
            return BlazeRedirectorResult(status=405, close=True)
        try:
            endpoint = destination()
        except (KeyError, ValueError):
            return BlazeRedirectorResult(status=503, close=True)
        return BlazeRedirectorResult(endpoint=endpoint)
