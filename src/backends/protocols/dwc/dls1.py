"""Nintendo DLS1 title policies, downloadable content and NAS day selection."""

import base64
import hashlib
import hmac
import os
import re
import time
from datetime import datetime
from io import BytesIO
from typing import Annotated, Literal
from urllib.parse import parse_qsl, quote, unquote

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.dwc.admin import authorized
from backends.protocols.dwc.nas import login_devtime
from core.contracts.dwc.http import MAX_REPLY, Request, Response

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
    password: str | None = None
    enabled: bool | None = None


class _Publication(BaseModel):
    gamecd: str
    filename: str
    description: str = Field(max_length=136)
    attrs: tuple[str, str, str]
    starts_at: _Timestamp | None = None
    ends_at: _Timestamp | None = None
    body_base64: str


def _valid_filename(name: str) -> bool:
    return (
        1 <= len(name) <= 32
        and name not in (".", "..")
        and "/" not in name
        and "\\" not in name
        and not _CONTROL.search(name)
    )


def _digest(password: str) -> str:
    # Nintendo title passcodes use the same digest as the Rust publication API.
    return hashlib.sha256(password.strip().encode()).hexdigest()


def _policy(db: Session, env: str, data: _Policy) -> Response:
    if not _CODE.fullmatch(data.gamecd):
        return Response(status=400)
    db.execute(
        text("""
            INSERT INTO dwc.dls1_policies
                (environment, gamecd, selection_mode, force_single_count, password_hash, enabled)
            VALUES (:env, :code, :mode, :single, :digest, :enabled)
            ON CONFLICT (environment, gamecd) DO UPDATE SET
                selection_mode = excluded.selection_mode,
                force_single_count = excluded.force_single_count,
                password_hash = excluded.password_hash,
                enabled = excluded.enabled
        """),
        {
            "env": env,
            "code": data.gamecd.upper(),
            "mode": data.selection_mode,
            "single": data.force_single_count,
            "digest": _digest(data.password) if data.password is not None else None,
            "enabled": data.enabled is not False,
        },
    )
    return Response(status=204)


def _publish(db: Session, env: str, data: _Publication) -> Response:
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
        return Response(status=400)
    body = base64.b64decode(data.body_base64, validate=True)
    if len(body) > _MAX_CONTENT:
        return Response(status=400)
    db.execute(
        text("""
            INSERT INTO dwc.dls1_content
                (environment, gamecd, filename, description, attr1, attr2, attr3, starts_at, ends_at, body)
            VALUES (:env, :code, :name, :description, :a, :b, :c, :start, :end, :body)
            ON CONFLICT (environment, gamecd, filename) DO UPDATE SET
                description = excluded.description, attr1 = excluded.attr1,
                attr2 = excluded.attr2, attr3 = excluded.attr3,
                starts_at = excluded.starts_at, ends_at = excluded.ends_at,
                body = excluded.body
        """),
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
    return Response(status=204)


def _admin(db: Session, env: str, req: Request) -> Response:
    if not os.getenv(_TOKEN, "").strip():
        return Response(status=404)
    if not authorized(req, _TOKEN):
        return Response(status=401)
    if len(req.body) > _MAX_JSON:
        return Response(status=413)
    if req.method == "DELETE":
        match = re.fullmatch(
            r"/internal/dls1/content/([A-Za-z0-9]{4})/([^/]+)", req.path
        )
        if not match:
            return Response(status=404)
        code, name = match.groups()
        name = unquote(name, errors="strict")
        if not _valid_filename(name):
            return Response(status=400)
        db.execute(
            text(
                "DELETE FROM dwc.dls1_content WHERE environment = :env AND gamecd = :code AND filename = :name"
            ),
            {"env": env, "code": code.upper(), "name": name},
        )
        return Response(status=204)
    if req.method != "POST":
        return Response(status=405)
    if (
        req.headers.get("content-type", "").partition(";")[0].strip().lower()
        != "application/json"
    ):
        return Response(status=415)
    if req.path == "/internal/dls1/policies":
        return _policy(db, env, _Policy.model_validate_json(req.body, strict=True))
    if req.path == "/internal/dls1/content":
        return _publish(
            db, env, _Publication.model_validate_json(req.body, strict=True)
        )
    return Response(status=404)


def _dls_host(request: Request) -> str:
    public = os.getenv("UNISPY_DLS1_PUBLIC_URL", "").strip().rstrip("/")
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
_AVAILABLE = """
    FROM dwc.dls1_content
    WHERE environment = :env AND gamecd = :code
        AND (starts_at IS NULL OR starts_at <= :now)
        AND (ends_at IS NULL OR ends_at >= :now)
        AND (:a = '' OR attr1 = :a)
        AND (:b = '' OR attr2 = :b)
        AND (:c = '' OR attr3 = :c)
"""


def _download(db: Session, env: str, request: Request) -> Response:
    if len(request.body) > 2 * 1024**2:
        return Response(status=413)
    fields = {
        key: value.strip()
        for key, value in parse_qsl(
            request.body.decode(),
            keep_blank_values=True,
            errors="strict",
            max_num_fields=64,
        )
    }
    action = fields.get("action", "").lower()
    code = fields.get("gamecd", "")
    if not action or not code:
        return Response(status=400, body=b"missing action or gamecd", headers=_TEXT)
    if not _CODE.fullmatch(code) or any("\x00" in v for v in fields.values()):
        return Response(status=400)
    headers = {**_TEXT, "X-DLS-Host": _dls_host(request)}
    args: dict[str, str | int] = {
        "env": env,
        "code": code.upper(),
        "now": int(time.time()),
        "a": fields.get("attr1", ""),
        "b": fields.get("attr2", ""),
        "c": fields.get("attr3", ""),
    }
    policy = db.execute(
        text("""
            SELECT selection_mode, force_single_count, password_hash, enabled
            FROM dwc.dls1_policies WHERE environment = :env AND gamecd = :code
            FOR SHARE
        """),
        args,
    ).one_or_none()
    if policy is None:
        if os.getenv(
            "UNISPY_DLS1_REQUIRE_TITLE_POLICY", "false"
        ).strip().lower() not in ("false", "0", "no", "off"):
            return Response(status=403, headers=headers)
    else:
        password = fields.get("passwd", "")
        if not policy.enabled or (
            policy.password_hash is not None
            and (
                not password
                or not hmac.compare_digest(_digest(password), policy.password_hash)
            )
        ):
            return Response(status=403, headers=headers)

    if action == "count":
        count = (
            1
            if policy and policy.force_single_count
            else db.scalar(text("SELECT count(*) " + _AVAILABLE), args)
        )
        return Response(body=str(count).encode(), headers=headers)
    if action == "contents":
        name = fields.get("contents", "")
        headers["Content-Type"] = "application/x-dsdl"
        body = None
        if _valid_filename(name):
            body = db.scalar(
                text("SELECT body " + _AVAILABLE + " AND filename = :name"),
                {**args, "name": name},
            )
        if body is None:
            return Response(status=404, headers=headers)
        headers["Content-Disposition"] = (
            f'attachment; filename="{name}"'
            if name.isascii() and '"' not in name
            else "attachment; filename*=UTF-8''" + quote(name, safe="")
        )
        return Response(body=bytes(body), headers=headers)
    if action != "list":
        return Response(headers=headers)

    single = policy is not None and policy.selection_mode == "token_date_single"
    return _listing(db, args, fields, headers, single)


def _listing(
    db: Session,
    args: dict[str, str | int],
    fields: dict[str, str],
    headers: dict[str, str],
    single: bool,
) -> Response:
    query = (
        "SELECT filename, description, attr1, attr2, attr3, octet_length(body) "
        + _AVAILABLE
    )
    if single:
        day = _ordinal(db, fields.get("token", ""))
        if day is None:
            sql = text(query + " ORDER BY random() LIMIT 1")
        else:
            # A zero-based ordinal cannot select beyond its own index.
            # Only a shorter list needs wrapping. Fetch at most 366 entries.
            sql = text(query + " ORDER BY filename LIMIT :stop")
            args["stop"] = day + 1
        rows = db.execute(sql, args).all()
        if not rows:
            return Response(body=b"\r\n", headers=headers)
        line = "\t".join(map(str, rows[(day or 0) % len(rows)]))
        return Response(body=(line + "\r\n").encode(), headers=headers)

    sql = text(
        query + " ORDER BY filename LIMIT :size OFFSET :start"
    ).execution_options(yield_per=256)
    page = {
        **args,
        "size": _page(fields.get("num", ""), None),
        "start": _page(fields.get("offset", ""), 0),
    }
    output = BytesIO()
    with db.execute(sql, page) as rows:
        for row in rows:
            output.write(("\t".join(map(str, row)) + "\r\n").encode())
            if output.tell() > MAX_REPLY:
                return Response(status=413, headers=headers)
    return Response(body=output.getvalue() or b"\r\n", headers=headers)


def handle(db: Session, request: Request) -> Response:
    env = os.getenv("UNISPY_DLS1_ENVIRONMENT", "development").strip().lower()
    if env not in ("development", "production"):
        return Response(status=503)
    if request.path == "/" and request.method in ("GET", "HEAD"):
        return Response(body=b"ok", headers=_TEXT)
    try:
        if request.path.startswith("/internal/dls1/"):
            return _admin(db, env, request)
        if request.path == "/download":
            if request.method != "POST":
                return Response(status=405)
            return _download(db, env, request)
    except ValueError:
        if request.path == "/download":
            return Response(status=400, body=b"invalid form body", headers=_TEXT)
        return Response(status=400)
    return Response(status=404)
