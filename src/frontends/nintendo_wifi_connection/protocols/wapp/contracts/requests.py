from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.wapp_requests as fnt

from ..abstractions.contracts import RequestBase


def _asset_path(value: str) -> str | None:
    path = value.strip().lstrip("/")
    if (
        not 1 <= len(path) <= 240
        or not path.isascii()
        or not path.isprintable()
        or "\\" in path
        or any(part in ("", ".", "..") for part in path.split("/"))
        or path.startswith("internal/")
    ):
        return None
    return path


class WAPPRequest(fnt.WAPPRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "WAPPRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = WAPPRequest(**data_dict)
        from frontends.nintendo_wifi_connection.library.publication import prepare

        prepare(data)
        if data.path == "/internal/wapp/assets" and data.method == "POST":
            import json
            from frontends.nintendo_wifi_connection.cache import _http_date

            try:
                values = json.loads(data.body)
                values["path"] = _asset_path(values["path"])
                date = (values.get("last_modified") or "").strip()
                if date:
                    modified = _http_date(date)
                    if modified is None:
                        raise ValueError
                    values["last_modified"] = int(modified.timestamp())
                else:
                    values["last_modified"] = None
                data.body = json.dumps(values).encode()
            except (ValueError, KeyError, AttributeError, TypeError, RecursionError):
                data.invalid_publication = True
        else:
            data.asset_key = _asset_path(data.asset_key) or ""
        return data
