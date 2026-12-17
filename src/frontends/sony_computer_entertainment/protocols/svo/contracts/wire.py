import re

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
    data = Command(
        name=name, signature=sig, language=lang, application_id=app_id, auth_key=auth
    )
    return call(
        request.model_copy(
            update={
                "body": b"",
                "query": "",
                "headers": {"x-svomac": request.headers.get("x-svomac", "")},
            }
        ),
        data,
    )
