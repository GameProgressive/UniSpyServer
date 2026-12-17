"""Legacy account reminder pages and the local recovery request queue."""

from core.settings import runtime_options

from sqlalchemy.orm import Session

import core.contracts.gamespy.account_web_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.partner import is_managed
from core.contracts.gamespy.account_web_results import AccountWebResult

from . import data as storage
from .requests import AccountWebRequest
from .responses import AccountWebResponse

_LOST = "/lostpassword.aspx"
_OLD = "/support/reqemail.asp"
_CSS = "/_master/_master_gamespyid/_css/gsid_controls.css"
_JS = "/_omniture/s_code.js"
_HTML = "text/html"
_FIELD = "_ctl0:PageBody:_ctl0:emailTextBox"
_PAGES = {
    _LOST: (
        _HTML,
        b"""<!doctype html>
<html lang="en"><head><meta charset="iso-8859-1">
<title>GameSpy account recovery</title>
<link rel="stylesheet" href="/_master/_master_gamespyid/_css/gsid_controls.css"></head>
<body><main><h1>Account recovery</h1>
<p>Enter your registered email to request account recovery.</p>
<form action="/lostpassword.aspx" method="post">
<label>Email <input type="email" name="_ctl0:PageBody:_ctl0:emailTextBox" required></label>
<button type="submit">Request recovery</button></form></main></body></html>""",
    ),
    _OLD: (
        _HTML,
        b"<!doctype html><title>Account recovery</title><p>Account not found.</p>",
    ),
    _CSS: (
        "text/css",
        b"body{font:16px/1.5 sans-serif;color:#192d44}main{max-width:34rem;margin:10vh auto;padding:1rem}button,input{padding:.55rem}",
    ),
    _JS: (
        "application/javascript",
        b"/* Local account service. Analytics disabled. */",
    ),
}


def _page(db: Session, path: str, status: int = 200) -> AccountWebResult:
    mime, default = _PAGES[path]
    key = ("gamespyarcade" if path == _OLD else "login-gamespy") + path
    page = storage.select_account_web_pages(db, {"path": key})
    return AccountWebResult(
        status=status,
        body=bytes(page) if page is not None else default,
        headers={
            "content-type": mime + "; charset=iso-8859-1",
            "cache-control": "no-store",
        },
    )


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
        path = request.path
        if path not in _PAGES:
            return AccountWebResult(status=404)
        if request.method not in ("GET", "HEAD") and not (
            path == _LOST and request.method == "POST"
        ):
            return AccountWebResult(status=405)
        if path != _OLD and request.method != "POST":
            return _page(db, path)
        if len(request.body) > 16 * 1024:
            return AccountWebResult(status=413)
        if (
            request.method == "POST"
            and request.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/x-www-form-urlencoded"
        ):
            return AccountWebResult(status=415)
        try:
            fields = dict(request.command.parameters())
            email = fields.get("email" if path == _OLD else _FIELD, "").strip()
        except ValueError:
            return AccountWebResult(status=400)
        if request.method == "HEAD" or not email:
            if path == _OLD:
                return AccountWebResult(
                    status=307, headers={"location": "/support/password.shtml"}
                )
            return _page(db, path)
        status = _claim(db, email) if _admit(db, request.client_ip) else 429
        if path == _OLD:
            if status == 200:
                return AccountWebResult(
                    status=303,
                    headers={"location": "https://login.gamespy.com/lostpassword.aspx"},
                )
            if status == 404:
                return _page(db, path)
            return AccountWebResult(status=status)
        return _page(db, path, 200 if status == 404 else status)
