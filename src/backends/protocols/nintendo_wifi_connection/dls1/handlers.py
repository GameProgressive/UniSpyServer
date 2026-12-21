"""Nintendo DLS1 title policies, downloadable content and NAS day selection."""

import time
from typing import Annotated, Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.dls1_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.nintendo_wifi_connection.admin import authorized
from backends.protocols.nintendo_wifi_connection.nintendo_authentication_server import (
    login_day,
)
from backends.services.account_grants import owns
from core.contracts.nintendo_wifi_connection.dls1_results import DLS1Result
from core.settings import runtime_options

from . import data as storage
from .requests import DLS1Request
from .responses import DLS1Response

_TOKEN = "UNISPY_DLS1_INTERNAL_TOKEN"
_MAX_CONTENT = 3 * 1024**2
_MAX_JSON = 4 * 1024**2 + 16 * 1024
_Timestamp = Annotated[int, Field(ge=-(2**63), lt=2**63)]


class _Policy(BaseModel):
    gamecd: str = Field(min_length=1, max_length=4)
    selection_mode: Literal["standard", "token_date_single"]
    force_single_count: bool
    account_grant: str | None = None
    grant_envelope: str | None = None
    enabled: bool | None = None


class _Publication(BaseModel):
    gamecd: str = Field(min_length=1, max_length=4)
    filename: str = Field(min_length=1, max_length=32)
    description: str = Field(max_length=136)
    attrs: tuple[str, str, str]
    starts_at: _Timestamp | None = None
    ends_at: _Timestamp | None = None


def _policy(db: Session, env: str, data: _Policy) -> DLS1Result:
    if bool(data.grant_envelope) != bool(data.account_grant):
        return DLS1Result(status=400)
    storage.insert_dls1_policies(
        db,
        {
            "env": env,
            "code": data.gamecd,
            "mode": data.selection_mode,
            "single": data.force_single_count,
            "digest": data.account_grant,
            "envelope": data.grant_envelope,
            "enabled": data.enabled is not False,
        },
    )
    return DLS1Result(status=204)


def _publish(
    db: Session,
    env: str,
    data: _Publication,
    body: bytes | None,
    asset_size: int | None,
) -> DLS1Result:
    if any(len(a) > 10 for a in data.attrs) or (
        data.starts_at is not None
        and data.ends_at is not None
        and data.starts_at > data.ends_at
    ):
        return DLS1Result(status=400)
    if body is None:
        return DLS1Result(status=400)
    if len(body) > _MAX_CONTENT or asset_size != len(body):
        return DLS1Result(status=400)
    storage.insert_dls1_content(
        db,
        {
            "env": env,
            "code": data.gamecd,
            "name": data.filename,
            "description": data.description,
            "a": data.attrs[0],
            "b": data.attrs[1],
            "c": data.attrs[2],
            "start": data.starts_at,
            "end": data.ends_at,
            "body": body,
            "asset_size": asset_size,
        },
    )
    return DLS1Result(status=204)


def _admin(db: Session, env: str, req: fnt.DLS1Request) -> DLS1Result:
    if not runtime_options.get(_TOKEN, "").strip():
        return DLS1Result(status=404)
    if not authorized(req, _TOKEN):
        return DLS1Result(status=401)
    if req.invalid_publication:
        return DLS1Result(status=400)
    if len(req.body) > _MAX_JSON:
        return DLS1Result(status=413)
    if req.method == "DELETE":
        if not req.game_code:
            return DLS1Result(status=404)
        if not req.asset_key or len(req.asset_key) > 32:
            return DLS1Result(status=400)
        storage.delete_dls1_content(
            db, {"env": env, "code": req.game_code, "name": req.asset_key}
        )
        return DLS1Result(status=204)
    if req.method != "POST":
        return DLS1Result(status=405)
    if (
        req.headers.get("content-type", "").partition(";")[0].strip().lower()
        != "application/json"
    ):
        return DLS1Result(status=415)
    if req.path == "/internal/dls1/policies":
        return _policy(db, env, _Policy.model_validate_json(req.body, strict=True))
    if req.path == "/internal/dls1/content":
        return _publish(
            db,
            env,
            _Publication.model_validate_json(req.body, strict=True),
            req.asset,
            req.asset_size,
        )
    return DLS1Result(status=404)


def _ordinal(db: Session, token: str) -> int | None:
    return login_day(db, token) if token else None


# The same availability and attribute predicates govern all three actions.
def _download(db: Session, env: str, request: fnt.DLS1Request) -> DLS1Result:
    if len(request.body) > 2 * 1024**2:
        return DLS1Result(status=413)
    attrs = request.attributes
    action = request.download_action
    code = request.game_code
    headers = {}
    args: dict[str, str | int] = {
        "env": env,
        "code": code,
        "now": int(time.time()),
        "a": attrs[0],
        "b": attrs[1],
        "c": attrs[2],
    }
    policy = storage.select_dls1_policies(db, args).one_or_none()
    if request.envelope_lookup:
        return DLS1Result(
            grant_envelope=(
                (policy.grant_envelope or "") if policy and policy.enabled else ""
            )
        )
    if policy is None:
        if runtime_options.get(
            "UNISPY_DLS1_REQUIRE_TITLE_POLICY", "false"
        ).strip().lower() not in ("false", "0", "no", "off"):
            return DLS1Result(status=403, headers=headers)
    else:
        if not policy.enabled or (
            policy.account_grant is not None
            and not owns(request.grant, policy.account_grant)
        ):
            return DLS1Result(status=403, headers=headers)

    if action == "count":
        count = (
            1
            if policy and policy.force_single_count
            else storage.select_download(db, args)
        )
        return DLS1Result(count=count, headers=headers)
    if action == "contents":
        name = request.filename

        body = None
        if name and len(name) <= 32:
            body = storage.select_download_download(db, {**args, "name": name})
        if body is None:
            return DLS1Result(status=404, headers=headers)
        return DLS1Result(body=bytes(body), headers=headers)
    if action != "list":
        return DLS1Result(headers=headers)

    single = policy is not None and policy.selection_mode == "token_date_single"
    return _listing(db, args, headers, single, request)


def _entry(row):
    from core.contracts.nintendo_wifi_connection.dls1_results import DownloadEntry

    return DownloadEntry(
        filename=row.filename,
        description=row.description,
        attributes=(row.attr1, row.attr2, row.attr3),
        size=row.asset_size,
    )


def _listing(
    db: Session,
    args: dict[str, str | int],
    headers: dict[str, str],
    single: bool,
    request: fnt.DLS1Request,
) -> DLS1Result:
    if single:
        index = request.candidate_index
        if index is None:
            return DLS1Result(
                candidate_count=storage.select_download(db, args),
                login_day=_ordinal(db, request.selection_token),
            )
        if not 0 <= index < 2**63:
            return DLS1Result(status=400)
        page = {**args, "size": 1, "start": index}
    else:
        page = {**args, "size": request.page_size, "start": request.start}
    output = []
    with storage.query_listing(db, page) as rows:
        for row in rows:
            values = _entry(row)
            output.append(values)
    return DLS1Result(rows=output, headers=headers)


class DLS1Handler(HandlerBase[DLS1Request]):
    _request: DLS1Request
    _result: DLS1Result
    response: DLS1Response

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = DLS1Result(status=self._error)
            return
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.DLS1Request) -> DLS1Result:
        env = (
            runtime_options.get("UNISPY_DLS1_ENVIRONMENT", "development")
            .strip()
            .lower()
        )
        if env not in ("development", "production"):
            return DLS1Result(status=503)
        try:
            if request.path.startswith("/internal/dls1/"):
                return _admin(db, env, request)
            if request.download_action:
                result = _download(db, env, request)
                result.public_url = runtime_options.get("UNISPY_DLS1_PUBLIC_URL", "")
                return result
        except ValueError:
            return DLS1Result(status=400)
        return DLS1Result(status=404)
