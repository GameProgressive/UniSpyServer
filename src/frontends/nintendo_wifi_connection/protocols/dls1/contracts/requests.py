import json
import re
from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.dls1_requests as fnt

from ..abstractions.contracts import RequestBase


_CODE = re.compile(r"[A-Za-z0-9]{4}")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def _valid_filename(name: str) -> bool:
    return (
        1 <= len(name) <= 32
        and name not in (".", "..")
        and "/" not in name
        and "\\" not in name
        and not _CONTROL.search(name)
    )


def _prepare_admin(data):
    try:
        if data.method == "DELETE":
            match = re.fullmatch(
                r"/internal/dls1/content/([A-Za-z0-9]{4})/([^/]+)", data.path
            )
            if match:
                data.game_code = match[1].upper()
                if not _valid_filename(data.asset_key):
                    raise ValueError
            return
        if data.method != "POST" or data.path not in (
            "/internal/dls1/policies",
            "/internal/dls1/content",
        ):
            return
        values = json.loads(data.body)
        if not _CODE.fullmatch(values["gamecd"]):
            raise ValueError
        values["gamecd"] = values["gamecd"].upper()
        if data.path == "/internal/dls1/content":
            if (
                not _valid_filename(values["filename"])
                or _CONTROL.search(values["description"])
                or any(_CONTROL.search(a) for a in values["attrs"])
            ):
                raise ValueError
        data.body = json.dumps(values, ensure_ascii=False).encode()
    except (KeyError, TypeError, ValueError, RecursionError):
        data.invalid_publication = True


class DLS1Request(fnt.DLS1Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "DLS1Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = DLS1Request(**data_dict)
        from frontends.nintendo_wifi_connection.library.publication import prepare

        prepare(data)
        if data.path.startswith("/internal/dls1/"):
            _prepare_admin(data)
        if data.asset is not None:
            data.asset_size = len(data.asset)
        return data
