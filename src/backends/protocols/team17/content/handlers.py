"""Read-only Team17 HTTP content and transactional operator publication."""

import base64
import re
from ipaddress import IPv6Address

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

import core.contracts.team17.content_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gateway import Response

from . import data as storage
from .requests import Team17Request
from .responses import Team17Response

_MAX_CATALOG = 16 * 1024**2


def normalize_host(value: str) -> str:
    host = value.strip().lower()
    if host.startswith("["):
        candidate = re.fullmatch(r"\[([a-f0-9.:]+)\](?::[0-9]+)?", host)
        if not candidate:
            raise ValueError("Invalid IPv6 host")
        return str(IPv6Address(candidate[1]))
    host = re.sub(r":[0-9]+$", "", host).rstrip(".")
    if not re.fullmatch(r"[a-z0-9_.-]{1,255}", host):
        raise ValueError("Invalid host")
    return host


def normalize_path(value: str) -> str:
    path = value.strip()
    return path if path.startswith("/") else "/" + path


class Title(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title_key: str
    display_name: str
    enabled: bool = True


class Resource(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title_key: str
    host: str
    path: str
    content_type: str = "text/plain; charset=windows-1252"
    cache_control: str = "no-cache"
    body: str | None = Field(default=None, repr=False)
    body_base64: str | None = Field(default=None, repr=False)
    enabled: bool = True

    @field_validator("content_type", "cache_control")
    @classmethod
    def valid_header(cls, value: str) -> str:
        if not re.fullmatch(r"[ -~]+", value):
            raise ValueError("Invalid HTTP header")
        return value

    def record(self) -> dict:
        if (self.body is None) == (self.body_base64 is None):
            raise ValueError("Supply exactly one of body or body_base64")
        data = (
            self.body.encode()
            if self.body is not None
            else base64.b64decode(self.body_base64 or "", validate=True)
        )
        return {
            **self.model_dump(exclude={"body", "body_base64"}),
            "host": normalize_host(self.host),
            "path": normalize_path(self.path),
            "body": data,
        }


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    titles: list[Title] = Field(default_factory=list)
    resources: list[Resource] = Field(default_factory=list)


def publish_catalog(db: Session, data: bytes, *, replace: bool = False) -> None:
    """Seed missing rows by default. An explicit publication updates supplied rows."""
    if len(data) > _MAX_CATALOG:
        raise ValueError("Catalogue exceeds 16 MiB")
    catalog = Catalog.model_validate_json(data)
    titles = [entry.model_dump() for entry in catalog.titles]
    resources = [entry.record() for entry in catalog.resources]
    if replace and (
        len({entry.title_key for entry in catalog.titles}) != len(titles)
        or len({(r["host"], r["path"]) for r in resources}) != len(resources)
    ):
        raise ValueError("Duplicate publication entry")

    title_conflict = resource_conflict = "NOTHING"
    if replace:
        title_conflict = """UPDATE SET display_name=excluded.display_name,
            enabled=excluded.enabled, updated_at=now()"""
        resource_conflict = """UPDATE SET title_key=excluded.title_key,
            content_type=excluded.content_type, body=excluded.body,
            cache_control=excluded.cache_control, enabled=excluded.enabled,
            updated_at=now()"""
    with db.begin_nested():
        if titles:
            storage.insert_titles(db, title_conflict, titles)
        if resources:
            storage.insert_content_resources(db, resource_conflict, resources)


class Team17Handler(HandlerBase[Team17Request]):
    _request: Team17Request
    _result: Response
    response: Team17Response

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.Team17Request) -> Response:
        if request.method not in ("GET", "HEAD"):
            return Response(status=405)
        try:
            host = normalize_host(request.headers["host"])
        except (KeyError, ValueError):
            return Response(status=400)
        row = storage.select_content_resources(
            db,
            {
                "host": host,
                "path": normalize_path(request.path),
                "head": request.method == "HEAD",
            },
        ).one_or_none()
        if not row:
            return Response(status=404)
        return Response(
            body=bytes(row.body) if row.body is not None else b"",
            headers={
                "Content-Length": str(row.length),
                "Content-Type": row.content_type,
                "Cache-Control": row.cache_control,
            },
        )
