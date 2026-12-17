"""C&C NAT address observation using a single fixed-width request."""

from sqlalchemy.orm import Session

import core.contracts.electronic_arts.command_and_conquer_mangler_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gateway import Delivery
from core.contracts.electronic_arts.command_and_conquer_mangler_results import (
    CNCManglerResult,
)

from .data import observed_peer
from .requests import CNCManglerRequest
from .responses import CNCManglerResponse


class CNCManglerHandler(HandlerBase[CNCManglerRequest]):
    _request: CNCManglerRequest
    _result: CNCManglerResult
    response: CNCManglerResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.CNCManglerRequest) -> CNCManglerResult:
        if (
            request.method != "UDP"
            or not 1 <= request.server_port <= 65532
            or not 1 <= request.client_port <= 65535
        ):
            return CNCManglerResult()
        peer = observed_peer(request.client_ip)
        if peer is None:
            return CNCManglerResult()
        # Respond only to the observed source. The packet's embedded address is opaque.
        return CNCManglerResult(
            deliveries=[
                Delivery(
                    body=b"",
                    host=str(peer),
                    port=request.client_port + i,
                    source_port=request.server_port + i,
                )
                for i in range(4 if request.command.multiple else 1)
                if request.client_port + i <= 65535
            ]
        )
