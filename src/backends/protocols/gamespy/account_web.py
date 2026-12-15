"""Legacy account reminder pages and the local recovery request queue."""

import os
from urllib.parse import parse_qsl

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.gamespy.partner import is_managed
from core.contracts.gateway import Request, Response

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


def _page(db: Session, path: str, status: int = 200) -> Response:
    mime, default = _PAGES[path]
    key = ("gamespyarcade" if path == _OLD else "login-gamespy") + path
    page = db.scalar(
        text("SELECT body FROM gamespy.account_web_pages WHERE path=:path"),
        {"path": key},
    )
    return Response(
        status=status,
        body=bytes(page) if page is not None else default,
        headers={
            "content-type": mime + "; charset=iso-8859-1",
            "cache-control": "no-store",
        },
    )


def _admit(db: Session, ip: str) -> bool:
    rate = int(os.getenv("UNISPY_ACCOUNT_WEB_MAX_REQUESTS_PER_SEC_PER_IP", "1"))
    if rate == 0:
        return True
    db.execute(
        text(
            "DELETE FROM gamespy.account_web_limits WHERE window_start<now()-interval '1 minute'"
        )
    )
    n = db.scalar(
        text("""INSERT INTO gamespy.account_web_limits AS l(client) VALUES(:ip)
        ON CONFLICT(client) DO UPDATE SET
            requests=CASE WHEN l.window_start<=excluded.window_start-interval '1 second'
                          THEN 1 ELSE l.requests+1 END,
            window_start=CASE WHEN l.window_start<=excluded.window_start-interval '1 second'
                              THEN excluded.window_start ELSE l.window_start END
        RETURNING requests"""),
        {"ip": ip},
    )
    return n is not None and n <= rate


def _claim(db: Session, email: str) -> int:
    if not email.isascii() or len(email) > 254 or any(ord(ch) < 32 for ch in email):
        return 404
    user = db.scalar(
        text("""SELECT id FROM gamespy.users
              WHERE email=:email AND NOT deleted AND NOT banned AND password<>''"""),
        {"email": email},
    )
    if user is None or is_managed(db, user):
        return 404
    cooldown = int(os.getenv("UNISPY_ACCOUNT_WEB_REMINDER_COOLDOWN_SECS", "300"))
    if not 0 < cooldown < 2**31:
        return 503
    queued = db.scalar(
        text("""WITH claimed AS (
            INSERT INTO gamespy.account_web_reminders AS r(user_id,next_allowed_at)
            VALUES(:user,clock_timestamp()+make_interval(secs=>:seconds))
            ON CONFLICT(user_id) DO UPDATE SET next_allowed_at=excluded.next_allowed_at
            WHERE r.next_allowed_at<=clock_timestamp() RETURNING user_id
        ) INSERT INTO gamespy.account_web_queue(user_id) SELECT user_id FROM claimed RETURNING request_id"""),
        {"user": user, "seconds": cooldown},
    )
    return 200 if queued else 429


def handle(db: Session, request: Request) -> Response:
    path = request.path
    if path not in _PAGES:
        return Response(status=404)
    if request.method not in ("GET", "HEAD") and not (
        path == _LOST and request.method == "POST"
    ):
        return Response(status=405)
    if path != _OLD and request.method != "POST":
        return _page(db, path)
    if len(request.body) > 16 * 1024:
        return Response(status=413)
    if (
        request.method == "POST"
        and request.headers.get("content-type", "").split(";")[0].strip().lower()
        != "application/x-www-form-urlencoded"
    ):
        return Response(status=415)
    try:
        raw = request.query if path == _OLD else request.body.decode()
        fields = dict(parse_qsl(raw, max_num_fields=100, errors="strict"))
        email = fields.get("email" if path == _OLD else _FIELD, "").strip()
    except ValueError:
        return Response(status=400)
    if request.method == "HEAD" or not email:
        if path == _OLD:
            return Response(status=307, headers={"location": "/support/password.shtml"})
        return _page(db, path)
    status = _claim(db, email) if _admit(db, request.client_ip) else 429
    if path == _OLD:
        if status == 200:
            return Response(
                status=303,
                headers={"location": "https://login.gamespy.com/lostpassword.aspx"},
            )
        if status == 404:
            return _page(db, path)
        return Response(status=status)
    return _page(db, path, 200 if status == 404 else status)
