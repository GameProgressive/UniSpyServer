"""Nintendo DWC NAS account bootstrap, GameSpy handoff and service location."""

from core.settings import runtime_options
import re
import secrets
from datetime import UTC, datetime

from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.nintendo_authentication_server_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.services.partner_auth import service as partner
from core.contracts.nintendo_wifi_connection.form import encode_dwc_form
from core.contracts.nintendo_wifi_connection.http import Request
from core.contracts.nintendo_wifi_connection.nintendo_authentication_server_results import (
    NASResult,
)

from . import data as store
from .profanity import filter_words
from .requests import NASRequest
from .responses import NASResponse

_ALPHABET = "0123456789abcdefghijklmnopqrstuv"
_BRANCH = re.compile("[A-Za-z0-9]{11}")


def dwc_user_name(userid: int, gsbrcd: str) -> str:
    """DWC uses a padded nine-digit base32 ID plus the game's branch code."""
    if not 0 <= userid < store.MAX_USER_ID or not _BRANCH.fullmatch(gsbrcd):
        raise ValueError("Invalid DWC identity")
    return (
        "".join(_ALPHABET[(userid >> shift) & 31] for shift in range(40, -1, -5))
        + gsbrcd
    )


def _error(reason: str = "Invalid credentials.") -> dict[str, str]:
    return {
        "retry": "1",
        "returncd": "3915",
        "locator": "gamespy.com",
        "reason": reason,
    }


def _login(
    db: Session,
    userid: int,
    gamecd: str,
    fields: dict[str, str],
    client_ip: str,
    grant: str,
) -> dict[str, str]:
    try:
        name = dwc_user_name(userid, fields.get("gsbrcd", ""))
        issuer = (
            runtime_options.get("UNISPY_NAS_REMOTE_AUTH_ISSUER", "nas").strip().lower()
        )
        ttl = int(
            runtime_options.get(
                "UNISPY_NAS_REMOTE_AUTH_TOKEN_TTL_SECS",
                runtime_options.get("UNISPY_REMOTE_AUTH_TOKEN_TTL_SECS", "900"),
            )
        )
        token, _ = partner.issue(
            db,
            issuer=issuer,
            partner_id=11,
            namespace_id=16,
            account_key=str(userid),
            profile_key=name,
            nick=name,
            uniquenick=name,
            email=f"{name}@nds",
            ttl=ttl,
            compact=True,
            binding=grant,
        )
    except ValueError:
        # No profile changes or local fallback when the issuer is not trusted.
        return _error()
    store.save_profile(db, userid, fields)
    store.save_login(
        db, token, userid, gamecd, fields["gsbrcd"], 0, client_ip, fields.get("devtime")
    )
    return {
        "retry": "0",
        "returncd": "001",
        "locator": "gamespy.com",
        "token": token,
    }


def _locate(
    db: Session, userid: int, gamecd: str, fields: dict[str, str], request: Request
) -> dict[str, str]:
    raw_profile = fields.get("profileid", "")
    profile = int(raw_profile) if re.fullmatch(r"[0-9]{1,10}", raw_profile) else 0
    token = secrets.token_hex(16)
    store.save_login(
        db,
        token,
        userid,
        gamecd,
        None,
        profile if profile < 2**32 else 0,
        request.client_ip,
        fields.get("devtime"),
    )
    svc = fields.get("svc")
    host = "n/a"
    if svc in {"9000", "9001"}:
        host = (
            runtime_options.get("UNISPY_NAS_DLS1_HOST", "").strip().rstrip("/")
            or request.headers.get("host", "").partition(",")[0].strip()
            or "n/a"
        )
    return {
        "retry": "0",
        "returncd": "007",
        "statusdata": "Y",
        "svchost": host,
        ("token" if svc == "9000" else "servicetoken"): token,
    }


def _account(
    db: Session, request: fnt.NASRequest, fields: dict[str, str]
) -> dict[str, str]:
    password = fields.pop("passwd", "")
    fields = {k: v.strip() for k, v in fields.items() if v.strip()}
    action = fields.get("action", "").lower()
    if action == "acctcreate":
        userid = store.create_account(db, password, request.grant_envelope)
        if userid is None:
            return _error()
        return {"retry": "0", "returncd": "002", "userid": str(userid)}
    if action not in {"login", "svcloc"}:
        return _error("Invalid NAS action.")
    raw_userid = fields.get("userid", "")
    if not re.fullmatch(r"[0-9]{1,20}", raw_userid) or any(
        "\x00" in v for v in fields.values()
    ):
        return _error()
    userid = int(raw_userid)
    branch = fields.get("gsbrcd", "")
    gamecd = fields.get("gamecd", "")
    if not gamecd and _BRANCH.fullmatch(branch):
        gamecd = branch[:4]
    if (
        not 0 < userid < store.MAX_USER_ID
        or not re.fullmatch("[A-Za-z0-9]{4}", gamecd)
        or not store.authenticate(db, userid, password)
    ):
        return _error()
    if action == "login":
        return _login(
            db, userid, gamecd, fields, request.client_ip, request.partner_grant
        )
    return _locate(db, userid, gamecd, fields, request)


class NASHandler(HandlerBase[NASRequest]):
    _request: NASRequest
    _result: NASResult
    response: NASResponse

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = NASResult(status=self._error)
            return
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.NASRequest) -> NASResult:
        node = runtime_options.get("UNISPY_NAS_NODE_HEADER", "wifiappe1").strip()
        if len(request.body) > 16 * 1024:
            return NASResult(status=413)
        if request.path == "/":
            if request.method not in {"GET", "HEAD"}:
                return NASResult(status=405)
            return NASResult(
                body=b"ok",
                headers={
                    "content-type": "text/html; charset=utf-8",
                    "x-organization": "Nintendo",
                    "server": "BigIP",
                    "node": node,
                },
            )
        if request.path not in {"/ac", "/pr"}:
            return NASResult(status=404)
        if request.method != "POST":
            return NASResult(status=405)
        fields = request.fields
        if fields is None:
            return NASResult(status=400, body=b"invalid form body")
        if request.envelope_lookup:
            uid = fields.get("userid", "").strip()
            return NASResult(
                grant_envelope=(
                    store.grant_envelope(db, int(uid))
                    if re.fullmatch("[0-9]{1,20}", uid)
                    else ""
                )
            )
        timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        if request.path == "/ac":
            reply = _account(db, request, fields)
            reply["datetime"] = timestamp
        else:
            reply = filter_words(fields.get("words", ""), timestamp)
        return NASResult(
            headers={"content-type": "text/plain; charset=utf-8", "node": node},
            body=encode_dwc_form(reply),
        )
