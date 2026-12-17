"""WiiConnect24 CGI, content delivery, and authenticated operator routes."""

from core.settings import runtime_options
import base64
import hashlib
import json
import re
from email.utils import formatdate, parsedate_to_datetime
from urllib.parse import parse_qsl, unquote

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.wii_connect_24_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.nintendo_wifi_connection.admin import authorized
from core.contracts.nintendo_wifi_connection.http import Request
from core.contracts.nintendo_wifi_connection.wii_connect_24_results import (
    WiiConnect24Result,
)

from . import data as storage
from . import mail
from .requests import WiiConnect24Request
from .responses import WiiConnect24Response

_TOKEN = "UNISPY_WIICONNECT24_INTERNAL_TOKEN"
_OPERATOR = "/internal/wiiconnect24/"


def _key(value: str) -> str:
    name = value.strip().lstrip("/")
    if not re.fullmatch(r"[ -~]{1,236}", name) or ".." in name or "\\" in name:
        raise ValueError("Invalid download key")
    return name


def _download(db: Session, request: Request) -> WiiConnect24Result:
    try:
        key = _key(unquote(request.path.split("/", 2)[2]))
    except ValueError:
        return WiiConnect24Result(status=404)
    row = storage.select_wc24_download_content(db, {"key": key}).first()
    if not row:
        return WiiConnect24Result(status=404)
    timestamp = int(row.updated_at.timestamp())
    headers = {"etag": row.etag, "last-modified": formatdate(timestamp, usegmt=True)}
    if "if-none-match" in request.headers:
        if any(
            part.strip() in ("*", row.etag)
            for part in request.headers["if-none-match"].split(",")
        ):
            return WiiConnect24Result(status=304, headers=headers)
    elif since := request.headers.get("if-modified-since"):
        try:
            if parsedate_to_datetime(since).timestamp() >= timestamp:
                return WiiConnect24Result(status=304, headers=headers)
        except (ValueError, OverflowError, OSError):
            pass
    headers.update({"server": "WiiConnect24", "content-type": row.content_type})
    return WiiConnect24Result(headers=headers, body=bytes(row.body))


class Task(BaseModel):
    model_config = ConfigDict(strict=True, str_strip_whitespace=True)
    task_id: str
    content_key: str
    owner_mlid: str | None = None
    app_id: str | None = None
    download_type: int = Field(3, ge=0, le=3)
    interval_minutes: int = Field(2880, ge=360, le=10080)
    server_interval_minutes: int | None = Field(None, ge=360, le=10080)
    retry_margin_minutes: int = Field(1440, ge=30, le=65535)
    priority: int = Field(192, ge=0, le=255)
    download_count: int = Field(1, ge=1, le=100)
    filename: str | None = None
    flags: int = Field(0, ge=0, le=0xFFFFFFFF)
    opt_out_flags: int = Field(0, ge=0, le=255)
    root_ca_id: int | None = Field(None, ge=0, le=3)
    user_parameter: int | None = Field(None, ge=0, le=0xFFFFFFFF)
    enabled: bool = True


def _list(db: Session, resource: str, request: Request) -> WiiConnect24Result:
    params = dict(parse_qsl(request.query, max_num_fields=20))
    owner = params.get("owner_mlid", "")
    cursor = params.get("after_mlid", "")
    if any(value and not mail.MLID.fullmatch(value) for value in (owner, cursor)):
        raise ValueError
    if resource == "accounts":
        limit = min(1000, max(1, int(params.get("limit", "500"))))
        rows = storage.select_wc24_accounts(db, {"cursor": cursor, "limit": limit})
        result = {"mlids": list(rows)}
    elif resource == "download-tasks":
        tasks = storage.select_wc24_download_tasks(
            db,
            {
                "owner": owner,
                "app": params.get("app_id", ""),
                "disabled": params.get("include_disabled") == "true",
            },
        )
        result = list(tasks)
    else:
        return WiiConnect24Result(status=404)
    return WiiConnect24Result(
        headers={"content-type": "application/json"}, body=json.dumps(result).encode()
    )


def _operator(db: Session, request: fnt.WiiConnect24Request) -> WiiConnect24Result:
    resource = request.path.removeprefix(_OPERATOR)
    if request.method == "GET":
        return _list(db, resource, request)
    if request.method not in ("POST", "DELETE"):
        return WiiConnect24Result(status=405)
    data = json.loads(request.body)
    if not isinstance(data, dict) or "\\u0000" in json.dumps(data):
        raise ValueError
    if resource == "download-content":
        key = _key(data["key"])
        if request.method == "DELETE":
            storage.delete_wc24_download_content(db, {"key": key})
            return WiiConnect24Result(status=204)
        body = base64.b64decode(data["body_base64"], validate=True)
        if not 0 < len(body) <= 512000:
            raise ValueError
        ctype = (data.get("content_type") or "").strip()
        if not re.fullmatch(r"[ -~]{1,128}", ctype):
            ctype = "application/octet-stream"
        etag = '"' + hashlib.sha256(body).hexdigest() + '"'
        storage.insert_wc24_download_content(
            db, {"key": key, "body": body, "etag": etag, "ctype": ctype}
        )
    elif resource == "download-tasks":
        key = _key(data["task_id"])
        if request.method == "DELETE":
            storage.delete_wc24_download_tasks(db, {"id": key})
            return WiiConnect24Result(status=204)
        task = Task.model_validate(data)
        task.task_id = key
        task.content_key = _key(task.content_key)
        task.owner_mlid = task.owner_mlid or None
        if task.filename:
            task.filename = _key(task.filename)
        if task.retry_margin_minutes > 20160 and task.retry_margin_minutes != 65535:
            raise ValueError
        if task.owner_mlid:
            if not mail.MLID.fullmatch(task.owner_mlid):
                raise ValueError
            if not storage.select_wc24_accounts_operator(db, {"id": task.owner_mlid}):
                return WiiConnect24Result(status=404)
        if not storage.select_wc24_download_content_operator(
            db, {"key": task.content_key}
        ):
            return WiiConnect24Result(status=404)
        storage.insert_wc24_download_tasks(
            db,
            {
                "id": key,
                "owner": task.owner_mlid,
                "key": task.content_key,
                "settings": task.model_dump_json(),
            },
        )
    elif resource == "mail" and request.method == "POST":
        sender = data["sender_mlid"].strip()
        recipient = data["recipient_mlid"].strip()
        body = base64.b64decode(data["body_base64"], validate=True)
        if (
            not sender
            or len(sender) > 256
            or not mail.MLID.fullmatch(recipient)
            or not 0 < len(body) <= mail.MAX_MAIL
        ):
            raise ValueError
        if not storage.select_wc24_accounts_2(db, {"id": recipient}):
            return WiiConnect24Result(status=404)
        if len(request.command.messages) != 1:
            return WiiConnect24Result(status=400)
        item = request.command.messages[0]
        if item.body != body or item.recipients != [recipient]:
            return WiiConnect24Result(status=400)
        mail.store(db, sender, item)
    else:
        return WiiConnect24Result(status=404)
    return WiiConnect24Result(status=204)


class WiiConnect24Handler(HandlerBase[WiiConnect24Request]):
    _request: WiiConnect24Request
    _result: WiiConnect24Result
    response: WiiConnect24Response

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = WiiConnect24Result(status=self._error)
            return
        self._result = self._process(self._session, self._request.data)

    def _process(
        self, db: Session, request: fnt.WiiConnect24Request
    ) -> WiiConnect24Result:
        if request.path.startswith(_OPERATOR):
            if not authorized(request, _TOKEN):
                return WiiConnect24Result(
                    status=401 if runtime_options.get(_TOKEN) else 404
                )
            if len(request.body) > 12 * 1024**2:
                return WiiConnect24Result(status=413)
            try:
                return _operator(db, request)
            except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
                return WiiConnect24Result(status=400)
        if len(request.body) > 1024**2:
            return WiiConnect24Result(status=413)
        if request.path == "/" and request.method in ("GET", "HEAD"):
            return WiiConnect24Result(
                body=b"ok", headers={"content-type": "text/plain; charset=utf-8"}
            )
        if request.path.startswith(("/download/", "/content/")):
            return (
                _download(db, request)
                if request.method in ("GET", "HEAD")
                else WiiConnect24Result(status=405)
            )
        match = re.fullmatch(r"/cgi-bin/([a-z]+)\.cgi", request.path)
        if not match or match[1] not in mail.CGI:
            return WiiConnect24Result(status=404)
        return (
            mail.dispatch(db, request, match[1])
            if request.method == "POST"
            else WiiConnect24Result(status=405)
        )
