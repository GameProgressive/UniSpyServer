import json
import re
from pydantic import BaseModel
from .mail import MLID

import core.contracts.nintendo_wifi_connection.wii_connect_24_requests as fnt

from ..abstractions.contracts import RequestBase


def _key(value: str) -> str:
    name = value.strip().lstrip("/")
    if not re.fullmatch(r"[ -~]{1,236}", name) or ".." in name or "\\" in name:
        raise ValueError("Invalid download key")
    return name


def _operator(data):
    try:
        if data.method == "GET":
            for field in ("owner_mlid", "after_mlid"):
                if value := data.filters.get(field):
                    if not MLID.fullmatch(value):
                        raise ValueError
            return
        values = json.loads(data.body)
        resource = data.path.rsplit("/", 1)[-1]
        if resource == "download-content":
            values["key"] = _key(values["key"])
        elif resource == "download-tasks":
            values["task_id"] = _key(values["task_id"])
            if data.method == "POST":
                values["content_key"] = _key(values["content_key"])
                if values.get("filename"):
                    values["filename"] = _key(values["filename"])
                if owner := values.get("owner_mlid"):
                    if not MLID.fullmatch(owner.strip()):
                        raise ValueError
        elif resource == "mail":
            if not MLID.fullmatch(values["recipient_mlid"].strip()):
                raise ValueError
        data.body = json.dumps(values).encode()
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        data.invalid_publication = True


class WiiConnect24Request(fnt.WiiConnect24Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "WiiConnect24Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = WiiConnect24Request(**data_dict)
        from frontends.nintendo_wifi_connection.library.publication import prepare

        prepare(data)

        if data.path.startswith("/internal/wiiconnect24/"):
            _operator(data)
        elif data.path.startswith(("/download/", "/content/")):
            data.download = True
            try:
                data.asset_key = _key(data.asset_key.split("/", 2)[2])
            except ValueError:
                data.asset_key = ""
        elif match := re.fullmatch(r"/cgi-bin/([a-z]+)\.cgi", data.path):
            data.mail_action = match[1]
            if data.mail_action in ("receive", "delete"):
                receive = data.mail_action == "receive"
                value = (data.fields or {}).get("maxsize" if receive else "delnum", "")
                data.mail_limit = (
                    int(value)
                    if re.fullmatch("[0-9]{1,19}", value)
                    else (203776 if receive else 0)
                )
        return data
