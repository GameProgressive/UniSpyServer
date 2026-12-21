from xml.sax.saxutils import escape
import re
from core.contracts.gateway import Response
from . import templates

PREFIX = "/WARHAWK_SVML"
SVML = "text/svml;charset=UTF-8"


def _login(request, lang, sp, out, r):
    name, account_id, created, auth_key = (
        request.name,
        r.account_id,
        r.created,
        request.issued_token,
    )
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
    }
    out.cookies = [f"{key}={value}; Path=/" for key, value in cookies.items()]
    template = templates.SP_LOGIN if sp else templates.LOGIN
    out.body = template.format(
        name=name, length=len(name), account_id=account_id
    ).encode()


def render(request, r):
    out = Response.model_validate(r, from_attributes=True)
    if out.status != 200:
        return out
    domain = r.domain
    base = f"http://{domain}:10060{PREFIX}/"
    lang = request.language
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
            out.body = template.format(base=base, ip=r.ip).encode()
        case (
            "POST",
            "/account/Account_Login_Submit.jsp" | "/account/SP_Login_Submit.jsp",
        ):
            _login(request, lang, path.startswith("/account/SP_"), out, r)
            return out
        case "GET", "/account/Account_Logout.jsp":
            out.body = (
                b'<SVML> <_s name="firstpage" >\r\nfunction OnEnterPage()\r\n\r\n'
                b'gModule:ExitAll("file:///kin/menu/startscreen.jsp")\r\nend\r\n</_s>\r\n </SVML>'
            )
        case "GET", "/ticker/TickerStr.jsp":
            motd = escape(
                r.motd,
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
