from urllib.parse import parse_qsl

from core.contracts.gamespy.account_web_requests import Recovery
from core.contracts.gateway import Response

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


def exchange(name, request, call):
    path = request.path
    if path not in _PAGES:
        return Response(status=404)
    if request.method not in ("GET", "HEAD") and not (
        path == _LOST and request.method == "POST"
    ):
        return Response(status=405)
    email = ""
    if path == _OLD or request.method == "POST":
        if len(request.body) > 16384:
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
        if path == _OLD and (request.method == "HEAD" or not email):
            return Response(status=307, headers={"location": "/support/password.shtml"})
    key = ("gamespyarcade" if path == _OLD else "login-gamespy") + path
    result = call(
        request.model_copy(update={"query": "", "body": b""}),
        Recovery(page_key=key, email=email),
    )
    if path == _OLD:
        if result.status == 200:
            return Response(
                status=303,
                headers={"location": "https://login.gamespy.com/lostpassword.aspx"},
            )
        if result.status != 404:
            return result
    elif result.status == 404:
        result.status = 200
    mime, default = _PAGES[path]
    if result.headers.pop("x-use-default", None):
        result.body = default
    result.headers = {
        "content-type": mime + "; charset=iso-8859-1",
        "cache-control": "no-store",
    }
    return result
