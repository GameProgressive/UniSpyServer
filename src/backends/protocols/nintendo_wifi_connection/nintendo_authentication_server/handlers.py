"""Nintendo DWC NAS account bootstrap, GameSpy handoff and service location."""

from backends.services import client_sessions as shared
from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.nintendo_authentication_server_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.services.partner_auth import service as partner
from core.contracts.nintendo_wifi_connection.nintendo_authentication_server_results import (
    NASResult,
)
from core.settings import runtime_options

from . import data as store
from .profanity import filter_words
from .requests import NASRequest
from .responses import NASResponse


def _error(reason: str = "Invalid credentials.") -> NASResult:
    return NASResult(outcome="error", reason=reason)


def _login(
    db: Session,
    userid: int,
    gamecd: str,
    fields: dict[str, str],
    client_ip: str,
    grant: str,
    token: str,
    name: str,
    day: int | None,
) -> NASResult:
    try:
        if not name or not fields.get("gsbrcd"):
            return _error()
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
            prepared_token=token,
            binding=grant,
        )
    except ValueError:
        # No profile changes or local fallback when the issuer is not trusted.
        return _error()
    shared.opened(db, None, domain="nas", account=userid)
    shared.select_persona(db, issuer, 11, 16, userid, name, name, name)
    store.save_profile(db, userid, fields)
    store.save_login(
        db,
        token,
        userid,
        gamecd,
        fields["gsbrcd"],
        0,
        client_ip,
        fields.get("devtime"),
        day,
    )
    return NASResult(outcome="login", token=token)


def _locate(
    db: Session,
    userid: int,
    gamecd: str,
    fields: dict[str, str],
    request: fnt.NASRequest,
) -> NASResult:
    token = request.issued_token
    if not token:
        return _error()
    store.save_login(
        db,
        token,
        userid,
        gamecd,
        None,
        request.profile_id,
        request.client_ip,
        fields.get("devtime"),
        request.login_day,
    )
    host = ""
    if request.needs_host:
        host = (
            runtime_options.get("UNISPY_NAS_DLS1_HOST", "").strip().rstrip("/")
            or request.service_host
        )
    return NASResult(
        outcome="locate", token=token, host=host, service_token=request.service_token
    )


def _account(db: Session, request: fnt.NASRequest, fields: dict[str, str]) -> NASResult:
    password = fields.pop("passwd", "")
    if request.account_action == "create":
        userid = store.create_account(db, password, request.grant_envelope)
        return (
            NASResult(outcome="created", user_id=userid)
            if userid is not None
            else _error()
        )
    if request.account_action == "unknown":
        return NASResult(outcome="unsupported")
    userid, gamecd = request.user_id, request.game_code
    if (
        request.account_action not in ("login", "locate")
        or not 0 < userid < store.MAX_USER_ID
        or (
            not shared.linked(db, "nas", userid)
            and not store.authenticate(db, userid, password)
        )
    ):
        return _error()
    if request.account_action == "login":
        return _login(
            db,
            userid,
            gamecd,
            fields,
            request.client_ip,
            request.partner_grant,
            request.issued_token,
            request.profile_name,
            request.login_day,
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
        if request.envelope_lookup:
            return NASResult(
                grant_envelope=store.grant_envelope(db, request.user_id)
                if 0 < request.user_id < store.MAX_USER_ID
                else ""
            )
        if request.account_action == "health":
            return NASResult(outcome="health", node=node)
        if request.account_action == "filter":
            return NASResult(
                outcome="filter", matches=filter_words(request.words), node=node
            )
        result = _account(db, request, request.fields or {})
        result.node = node
        return result
