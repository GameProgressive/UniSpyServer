"""Warhawk SVO bootstrap and local compatibility sessions."""

from core.settings import runtime_options
import hashlib
import re

from sqlalchemy.orm import Session

import core.contracts.sony_computer_entertainment.svo_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.sony_computer_entertainment.svo_results import SVOResult

from . import data as storage

from .requests import SVORequest
from .responses import SVOResponse

PREFIX = "/WARHAWK_SVML"
SVML = "text/svml;charset=UTF-8"
XML = "text/xml"


def _auth_hash(key: str) -> bytes:
    return hashlib.sha256(key.encode()).digest()


def _login(db: Session, request: fnt.SVORequest, out: SVOResult) -> None:
    name = request.name
    if not name or not request.issued_token:
        out.status = 403
        return
    app_id = request.application_id
    account_id = storage.insert_svo_accounts(
        db, {"app_id": app_id, "name": name}
    ).scalar_one()
    auth_key = request.issued_token
    storage.delete_svo_sessions(db)
    created = storage.insert_svo_sessions(
        db, {"digest": _auth_hash(auth_key), "account": account_id}
    ).scalar_one()
    out.account_id = account_id
    out.created = str(created)


class SVOHandler(HandlerBase[SVORequest]):
    _request: SVORequest
    _result: SVOResult
    response: SVOResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.SVORequest) -> SVOResult:
        if len(request.body) > 1024**2:
            return SVOResult(status=413)
        if request.path.split("/", 2)[1] != PREFIX[1:]:
            return SVOResult(status=404, headers={"content-type": XML})
        out = SVOResult(headers={"content-type": XML})
        domain = runtime_options.get("UNISPY_SVO_DOMAIN", "127.0.0.1")
        if not re.fullmatch("[A-Za-z0-9.-]{1,253}", domain):
            return SVOResult(status=503)
        out.domain = domain
        out.ip = request.client_ip
        path = request.path.removeprefix(PREFIX)
        if request.method == "POST" and path in (
            "/account/Account_Login_Submit.jsp",
            "/account/SP_Login_Submit.jsp",
        ):
            _login(db, request, out)
        elif (
            request.method == "GET"
            and path == "/account/Account_Logout.jsp"
            and request.auth_key is not None
        ):
            storage.delete_svo_sessions_handle(
                db, {"hash": _auth_hash(request.auth_key)}
            )
        elif request.method == "GET" and path == "/ticker/TickerStr.jsp":
            out.motd = runtime_options.get("UNISPY_SVO_MOTD", "Welcome to UniSpy")
        return out
