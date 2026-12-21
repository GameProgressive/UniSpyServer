"""Legacy account reminder pages and the local recovery request queue."""

from sqlalchemy.orm import Session

import core.contracts.gamespy.account_web_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.partner import is_managed
from core.contracts.gamespy.account_web_results import AccountWebResult
from core.settings import runtime_options

from . import data as storage
from .requests import AccountWebRequest
from .responses import AccountWebResponse


def _admit(db: Session, ip: str) -> bool:
    rate = int(
        runtime_options.get("UNISPY_ACCOUNT_WEB_MAX_REQUESTS_PER_SEC_PER_IP", "1")
    )
    if rate == 0:
        return True
    storage.delete_account_web_limits(db)
    n = storage.insert_account_web_limits(db, {"ip": ip})
    return n is not None and n <= rate


def _claim(db: Session, email: str) -> int:
    if not email.isascii() or len(email) > 254 or any(ord(ch) < 32 for ch in email):
        return 404
    user = storage.select_users(db, {"email": email})
    if user is None or is_managed(db, user):
        return 404
    cooldown = int(
        runtime_options.get("UNISPY_ACCOUNT_WEB_REMINDER_COOLDOWN_SECS", "300")
    )
    if not 0 < cooldown < 2**31:
        return 503
    queued = storage.with_account_web_reminders(db, {"user": user, "seconds": cooldown})
    return 200 if queued else 429


class AccountWebHandler(HandlerBase[AccountWebRequest]):
    _request: AccountWebRequest
    _result: AccountWebResult
    response: AccountWebResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.AccountWebRequest) -> AccountWebResult:
        status = 200
        if request.email:
            status = _claim(db, request.email) if _admit(db, request.client_ip) else 429
        page = storage.select_account_web_pages(db, {"path": request.page_key})
        return AccountWebResult(
            status=status,
            body=bytes(page) if page is not None else b"",
            use_default=page is None,
        )
