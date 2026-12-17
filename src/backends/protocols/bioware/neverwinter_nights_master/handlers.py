"""Neverwinter Nights 1 and 2 BioWare master datagram service."""

from sqlalchemy.orm import Session

import core.contracts.bioware.neverwinter_nights_master_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gateway import Delivery
from core.contracts.bioware.neverwinter_nights_master_results import NWMasterResult

from .account import account
from .buddies import buddies
from .registry import registry
from .requests import NWMasterRequest
from .responses import NWMasterResponse


class NWMasterHandler(HandlerBase[NWMasterRequest]):
    _request: NWMasterRequest
    _result: NWMasterResult
    response: NWMasterResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.NWMasterRequest) -> NWMasterResult:
        if request.body or request.method != "UDP" or not request.client_port:
            return NWMasterResult()
        cmd = request.command
        try:
            if cmd.tag in {"BMMA", "BMCA", "BMCC", "BMPA"}:
                packets = account(db, cmd)
            elif cmd.tag in {"BMAU", "BMST", "BMSU", "BMMO", "BMHB", "BMDC"}:
                return NWMasterResult(body=registry(db, request, cmd))
            else:
                return NWMasterResult(body=buddies(db, cmd))
        except ValueError:
            return NWMasterResult()

        return NWMasterResult(
            body=packets[0],
            deliveries=[
                Delivery(
                    body=packet,
                    host=request.client_ip,
                    port=request.client_port,
                    source_port=request.server_port,
                )
                for packet in packets[1:]
            ],
        )
