import hashlib
import re
import secrets

from core.contracts.gateway import Request, Response
from core.contracts.sony_computer_entertainment.svo import Command


def _param(query: str, key: str, default: str) -> str:
    # The client expects the original percent escapes and '+' characters.
    return next(
        (
            item[len(key) + 1 :]
            for item in query.split("&")
            if item.startswith(key + "=")
        ),
        default,
    )


def exchange(name, request: Request, call) -> Response:
    if len(request.body) > 1024**2:
        return Response(status=413)
    name = (
        re.sub(rb"[^a-zA-Z0-9]", b"", request.body[82:114]).decode()
        if len(request.body) >= 114
        else ""
    )
    sig = _param(request.query, "sig", "")
    raw = _param(request.query, "applicationID", "0")
    app_id = int(raw) if re.fullmatch("[+-]?[0-9]{1,10}", raw) else 0
    if not -(2**31) <= app_id < 2**31:
        app_id = 0

    lang = _param(request.query, "languageID", "1" if request.method == "GET" else "0")

    auth = None
    for cookie in request.headers.get("cookie", "").split(";"):
        key, _, value = cookie.strip().partition("=")
        if key == "AuthKey":
            auth = value
            break
    data = Command(name=name, language=lang, application_id=app_id, auth_key=auth)
    if request.path.split("/", 2)[1] != "WARHAWK_SVML":
        return Response(status=404, headers={"content-type": "text/xml"})
    client_mac = request.headers.get("x-svomac", "")
    if len(client_mac) != 32 or not client_mac.isascii():
        return Response(status=403, headers={"content-type": "text/xml"})
    mac = hashlib.md5(
        client_mac.encode() + b"sp9ck0348sld00000000000000000000", usedforsecurity=False
    ).hexdigest()
    if not re.fullmatch(r"[0-9]{1,10}", lang):
        return Response(
            status=403, headers={"content-type": "text/xml", "x-svomac": mac}
        )
    if request.method == "POST" and request.path in {
        "/WARHAWK_SVML/account/Account_Login_Submit.jsp",
        "/WARHAWK_SVML/account/SP_Login_Submit.jsp",
    }:
        if not re.fullmatch(r"[A-Za-z0-9+/%=._-]{0,4096}", sig):
            return Response(
                status=403, headers={"content-type": "text/xml", "x-svomac": mac}
            )
        data.issued_token = secrets.token_hex(32)
        data.operation = "login"
    elif (
        request.method == "GET"
        and request.path == "/WARHAWK_SVML/account/Account_Logout.jsp"
    ):
        data.operation = "logout"
    elif (
        request.method == "GET" and request.path == "/WARHAWK_SVML/ticker/TickerStr.jsp"
    ):
        data.operation = "ticker"
    reply = call(
        request.model_copy(
            update={
                "body": b"",
                "query": "",
                "headers": {},
            }
        ),
        data,
    )
    reply.headers.setdefault("content-type", "text/xml")
    from types import SimpleNamespace

    from .render import render

    reply = render(
        SimpleNamespace(
            method=request.method,
            path=request.path,
            name=name,
            language=lang,
            issued_token=data.issued_token,
        ),
        reply,
    )
    if data.issued_token and reply.cookies:
        if request.path.endswith("/SP_Login_Submit.jsp"):
            sig += "=="
        reply.cookies.append(f"Sig={sig}; Path=/")
    if reply.status != 502:
        reply.headers["x-svomac"] = mac
    return reply
