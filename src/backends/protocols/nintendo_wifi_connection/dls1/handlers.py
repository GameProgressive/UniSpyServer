"""Nintendo DLS1 title policies, downloadable content and NAS day selection."""

import re
import time
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import quote

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.dls1_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.nintendo_wifi_connection.admin import authorized
from backends.protocols.nintendo_wifi_connection.nintendo_authentication_server import (
    login_devtime,
)
from backends.services.account_grants import owns
from core.contracts.nintendo_wifi_connection.dls1_results import DLS1Result
from core.contracts.nintendo_wifi_connection.http import MAX_REPLY, Request
from core.settings import runtime_options

from . import data as storage
from .requests import DLS1Request
from .responses import DLS1Response

_TOKEN = "UNISPY_DLS1_INTERNAL_TOKEN"
_TEXT = {"Content-Type": "text/plain; charset=utf-8"}
_MAX_CONTENT = 3 * 1024**2
_MAX_JSON = 4 * 1024**2 + 16 * 1024
_CODE = re.compile(r"[A-Za-z0-9]{4}")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_Timestamp = Annotated[int, Field(ge=-(2**63), lt=2**63)]


class _Policy(BaseModel):
    gamecd: str
    selection_mode: Literal["standard", "token_date_single"]
    force_single_count: bool
    account_grant: str | None = None
    grant_envelope: str | None = None
    enabled: bool | None = None


class _Publication(BaseModel):
    gamecd: str
    filename: str
    description: str = Field(max_length=136)
    attrs: tuple[str, str, str]
    starts_at: _Timestamp | None = None
    ends_at: _Timestamp | None = None


def _valid_filename(name: str) -> bool:
    return (
        1 <= len(name) <= 32
        and name not in (".", "..")
        and "/" not in name
        and "\\" not in name
        and not _CONTROL.search(name)
    )


def _policy(db: Session, env: str, data: _Policy) -> DLS1Result:
    if not _CODE.fullmatch(data.gamecd) or bool(data.grant_envelope) != bool(
        data.account_grant
    ):
        return DLS1Result(status=400)
    storage.insert_dls1_policies(
        db,
        {
            "env": env,
            "code": data.gamecd.upper(),
            "mode": data.selection_mode,
            "single": data.force_single_count,
            "digest": data.account_grant,
            "envelope": data.grant_envelope,
            "enabled": data.enabled is not False,
        },
    )
    return DLS1Result(status=204)


def _publish(
    db: Session, env: str, data: _Publication, body: bytes | None
) -> DLS1Result:
    if (
        not _CODE.fullmatch(data.gamecd)
        or not _valid_filename(data.filename)
        or _CONTROL.search(data.description)
        or any(len(a) > 10 or _CONTROL.search(a) for a in data.attrs)
        or (
            data.starts_at is not None
            and data.ends_at is not None
            and data.starts_at > data.ends_at
        )
    ):
        return DLS1Result(status=400)
    if body is None:
        return DLS1Result(status=400)
    if len(body) > _MAX_CONTENT:
        return DLS1Result(status=400)
    storage.insert_dls1_content(
        db,
        {
            "env": env,
            "code": data.gamecd.upper(),
            "name": data.filename,
            "description": data.description,
            "a": data.attrs[0],
            "b": data.attrs[1],
            "c": data.attrs[2],
            "start": data.starts_at,
            "end": data.ends_at,
            "body": body,
        },
    )
    return DLS1Result(status=204)


def _admin(db: Session, env: str, req: Request) -> DLS1Result:
    if not runtime_options.get(_TOKEN, "").strip():
        return DLS1Result(status=404)
    if not authorized(req, _TOKEN):
        return DLS1Result(status=401)
    if req.invalid_publication:
        return DLS1Result(status=400)
    if len(req.body) > _MAX_JSON:
        return DLS1Result(status=413)
    if req.method == "DELETE":
        match = re.fullmatch(
            r"/internal/dls1/content/([A-Za-z0-9]{4})/([^/]+)", req.path
        )
        if not match:
            return DLS1Result(status=404)
        code, name = match.groups()
        name = req.asset_key
        if not _valid_filename(name):
            return DLS1Result(status=400)
        storage.delete_dls1_content(
            db, {"env": env, "code": code.upper(), "name": name}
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
            db, env, _Publication.model_validate_json(req.body, strict=True), req.asset
        )
    return DLS1Result(status=404)


def _dls_host(request: Request) -> str:
    public = runtime_options.get("UNISPY_DLS1_PUBLIC_URL", "").strip().rstrip("/")
    if public and public.isascii() and not _CONTROL.search(public):
        return public + "/"
    host = request.headers.get("host", "").partition(",")[0].strip()
    if not re.fullmatch(
        r"(?:[\w.-]+|\[[0-9a-fA-F:.]+\])(?::[0-9]{1,5})?", host, re.ASCII
    ):
        host = "127.0.0.1"
    return f"http://{host}/"


def _page(value: str, default: int | None) -> int | None:
    value = value.removeprefix("+")
    if value.isascii() and value.isdecimal() and len(value) <= 20:
        return min(int(value), 2**63 - 1)
    return default


def _ordinal(db: Session, token: str) -> int | None:
    devtime = login_devtime(db, token) if token else None
    if devtime and re.fullmatch(r"\d{12}", devtime, re.ASCII):
        try:
            day = datetime.strptime(devtime, "%y%m%d%H%M%S").timetuple().tm_yday
        except ValueError:
            pass
        else:
            return day - 1
    return None


# The same availability and attribute predicates govern all three actions.
def _download(db: Session, env: str, request: fnt.DLS1Request) -> DLS1Result:
    if len(request.body) > 2 * 1024**2:
        return DLS1Result(status=413)
    fields = {key: value.strip() for key, value in request.parameters()}
    action = fields.get("action", "").lower()
    code = fields.get("gamecd", "")
    if not action or not code:
        return DLS1Result(status=400, body=b"missing action or gamecd", headers=_TEXT)
    if not _CODE.fullmatch(code) or any("\x00" in v for v in fields.values()):
        return DLS1Result(status=400)
    headers = {**_TEXT, "X-DLS-Host": _dls_host(request)}
    args: dict[str, str | int] = {
        "env": env,
        "code": code.upper(),
        "now": int(time.time()),
        "a": fields.get("attr1", ""),
        "b": fields.get("attr2", ""),
        "c": fields.get("attr3", ""),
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
            and not owns(fields.get("passwd", ""), policy.account_grant)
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
        name = fields.get("contents", "")
        headers["Content-Type"] = "application/x-dsdl"
        body = None
        if _valid_filename(name):
            body = storage.select_download_download(db, {**args, "name": name})
        if body is None:
            return DLS1Result(status=404, headers=headers)
        headers["Content-Disposition"] = (
            f'attachment; filename="{name}"'
            if name.isascii() and '"' not in name
            else "attachment; filename*=UTF-8''" + quote(name, safe="")
        )
        return DLS1Result(body=bytes(body), headers=headers)
    if action != "list":
        return DLS1Result(headers=headers)

    single = policy is not None and policy.selection_mode == "token_date_single"
    return _listing(db, args, fields, headers, single)


def _listing(
    db: Session,
    args: dict[str, str | int],
    fields: dict[str, str],
    headers: dict[str, str],
    single: bool,
) -> DLS1Result:
    if single:
        day = _ordinal(db, fields.get("token", ""))
        rows = storage.single_listing(db, args, day).all()
        selected = [list(map(str, rows[(day or 0) % len(rows)]))] if rows else []
        return DLS1Result(rows=selected, headers=headers)

    page = {
        **args,
        "size": _page(fields.get("num", ""), None),
        "start": _page(fields.get("offset", ""), 0),
    }
    output = []
    size = 0
    with storage.query_listing(db, page) as rows:
        for row in rows:
            values = list(map(str, row))
            size += sum(len(v) for v in values) + len(values) + 1
            if size > MAX_REPLY:
                return DLS1Result(status=413, headers=headers)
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
        if request.path == "/" and request.method in ("GET", "HEAD"):
            return DLS1Result(body=b"ok", headers=_TEXT)
        try:
            if request.path.startswith("/internal/dls1/"):
                return _admin(db, env, request)
            if request.path == "/download":
                if request.method != "POST":
                    return DLS1Result(status=405)
                return _download(db, env, request)
        except ValueError:
            if request.path == "/download":
                return DLS1Result(status=400, body=b"invalid form body", headers=_TEXT)
            return DLS1Result(status=400)
        return DLS1Result(status=404)
