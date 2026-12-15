"""Warhawk SVO bootstrap and local compatibility sessions."""

import hashlib
import os
import re
import secrets
from xml.sax.saxutils import escape

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Request, Response

from . import templates

PREFIX = "/WARHAWK_SVML"
SVML = "text/svml;charset=UTF-8"
XML = "text/xml"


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


def _auth_hash(key: str) -> bytes:
    return hashlib.sha256(key.encode()).digest()


def _login(db: Session, request: Request, lang: str, sp: bool, out: Response) -> None:
    name = re.sub(rb"[^a-zA-Z0-9]", b"", request.body[82:114]).decode()
    sig = _param(request.query, "sig", "")
    if (
        len(request.body) < 114
        or not name
        or not re.fullmatch(r"[A-Za-z0-9+/%=._-]{0,4096}", sig)
    ):
        out.status = 403
        return
    raw = _param(request.query, "applicationID", "0")
    app_id = int(raw) if re.fullmatch("[+-]?[0-9]{1,10}", raw) else 0
    if not -(2**31) <= app_id < 2**31:
        app_id = 0

    account_id = db.execute(
        text("""
        INSERT INTO sce.svo_accounts (app_id, name) VALUES (:app_id, :name)
        ON CONFLICT (app_id,name) DO UPDATE SET name=excluded.name
        RETURNING account_id
    """),
        {"app_id": app_id, "name": name},
    ).scalar_one()
    auth_key = secrets.token_hex(32)
    db.execute(text("DELETE FROM sce.svo_sessions WHERE expires_at<=now()"))
    created = db.execute(
        text("""
        INSERT INTO sce.svo_sessions(key_hash,account_id) VALUES (:digest,:account)
        RETURNING floor(extract(epoch FROM created_at))::bigint
    """),
        {"digest": _auth_hash(auth_key), "account": account_id},
    ).scalar_one()
    cookies = {
        "LangID": lang,
        "AcctID": str(account_id),
        "NPCountry": "us",
        "ClanID": "-1",
        "AuthKeyTime": str(created),
        "NPLang": "1",
        "ModerateMode": "false",
        "TimeZone": "PST",
        "NPContentRating": "201326592",
        "AuthKey": auth_key,
        "AcctName": name,
        "OwnerID": "-255",
        "Sig": sig + "==" if sp else sig,
    }
    out.cookies = [f"{key}={value}; Path=/" for key, value in cookies.items()]
    template = templates.SP_LOGIN if sp else templates.LOGIN
    out.body = template.format(
        name=name, length=len(name), account_id=account_id
    ).encode()


def handle(db: Session, request: Request) -> Response:
    if len(request.body) > 1024**2:
        return Response(status=413)
    if request.path.split("/", 2)[1] != PREFIX[1:]:
        return Response(status=404, headers={"content-type": XML})
    client_mac = request.headers.get("x-svomac", "")
    if len(client_mac) != 32 or not client_mac.isascii():
        return Response(status=403, headers={"content-type": XML})
    mac = hashlib.md5(
        client_mac.encode() + b"sp9ck0348sld00000000000000000000", usedforsecurity=False
    )
    out = Response(headers={"x-svomac": mac.hexdigest(), "content-type": XML})
    domain = os.getenv("UNISPY_SVO_DOMAIN", "127.0.0.1")
    if not re.fullmatch("[A-Za-z0-9.-]{1,253}", domain):
        return Response(status=503)
    base = f"http://{domain}:10060{PREFIX}/"
    lang = _param(request.query, "languageID", "1" if request.method == "GET" else "0")
    if not re.fullmatch(r"[0-9]{1,10}", lang):
        out.status = 403
        return out
    path = request.path.removeprefix(PREFIX)
    match request.method, path:
        case "GET", "/index.jsp":
            out.status = 302
            out.cookies = [f"LangID={lang}; Path=/"]
            out.headers["location"] = base + "index1.jsp"
        case "GET", "/index1.jsp" | "/account/Account_Login.jsp":
            template = templates.BOOT if path == "/index1.jsp" else templates.LOGIN_PAGE
            out.body = template.format(base=base, ip=request.client_ip).encode()
        case (
            "POST",
            "/account/Account_Login_Submit.jsp" | "/account/SP_Login_Submit.jsp",
        ):
            _login(db, request, lang, path.startswith("/account/SP_"), out)
            return out
        case "GET", "/account/Account_Logout.jsp":
            for cookie in request.headers.get("cookie", "").split(";"):
                key, _, value = cookie.strip().partition("=")
                if key == "AuthKey":
                    db.execute(
                        text("DELETE FROM sce.svo_sessions WHERE key_hash=:hash"),
                        {"hash": _auth_hash(value)},
                    )
                    break
            out.body = (
                b'<SVML> <_s name="firstpage" >\r\nfunction OnEnterPage()\r\n\r\n'
                b'gModule:ExitAll("file:///kin/menu/startscreen.jsp")\r\nend\r\n</_s>\r\n </SVML>'
            )
        case "GET", "/ticker/TickerStr.jsp":
            motd = escape(
                os.getenv("UNISPY_SVO_MOTD", "Welcome to UniSpy"),
                {'"': "&quot;", "'": "&apos;"},
            )
            out.body = (
                '<?xml version="1.0" encoding="UTF-8"?>\r\n<SVML>\r\n'
                f'    <TEXT name="tickerStr">{motd}</TEXT>\r\n</SVML>'
            ).encode()
        case _:
            out.status = 403
            return out
    out.headers["content-type"] = SVML
    return out
