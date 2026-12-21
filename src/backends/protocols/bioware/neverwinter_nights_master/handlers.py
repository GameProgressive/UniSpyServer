"""Neverwinter Nights 1 and 2 BioWare master datagram service."""

from sqlalchemy.orm import Session

import core.contracts.bioware.neverwinter_nights_master_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase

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
        try:
            if request.action in {
                "challenge",
                "availability",
                "create_account",
                "login",
            }:
                return NWMasterResult(**account(db, request))
            elif request.action in {
                "authorize_keys",
                "server_status",
                "update_server",
                "update_module",
                "heartbeat",
                "disconnect",
            }:
                return NWMasterResult(**registry(db, request))
            else:
                return NWMasterResult(**buddies(db, request))
        except ValueError:
            return NWMasterResult()
