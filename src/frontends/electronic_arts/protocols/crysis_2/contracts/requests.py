import hashlib
import unicodedata

from pydantic import BaseModel

import core.contracts.electronic_arts.crysis_2_requests as fnt

from ..abstractions.contracts import RequestBase


class Crysis2Request(fnt.Crysis2Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Crysis2Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Crysis2Request(**data_dict)
        if data.path.startswith("/webdata/pc/"):
            from urllib.parse import unquote

            from .webdata import lookup

            try:
                data.resource, data.alternative = lookup(
                    unquote(data.path.removeprefix("/webdata/pc/"))
                )
                data.allow_fallback = data.alternative == "rss-English.xml"
                data.use_overrides = data.resource == "datapatch.szxml"
            except ValueError:
                pass
        if data.method == "POST" and data.pairs is not None:
            fields = dict(data.pairs)
            data.metadata = fields if len(fields) == len(data.pairs) else None
            data.media_type = data.headers.get("content-type")
            try:
                data.flags = (
                    _flag(fields["isserver"]),
                    _flag(fields["append"]),
                    _flag(fields.get("isstream", "0")),
                )
                data.logical_file_id = _identity(
                    fields, fields["isserver"].strip().lower() in ("1", "true")
                )
            except (KeyError, ValueError):
                data.logical_file_id = None
        data.operation = "upload" if data.method == "POST" else "download"
        data.pairs = []
        return data


def _identity(fields: dict[str, str], is_server: bool) -> str:
    digest = hashlib.sha256()
    for key in ("session2", "client", "platform", "filename"):
        value = fields[key]
        binary = value.encode()
        if not 1 <= len(binary) <= 1024 or any(
            unicodedata.category(c) == "Cc" for c in value
        ):
            raise ValueError("Invalid telemetry identity")
        digest.update(len(binary).to_bytes(8, "big"))
        digest.update(binary)
    digest.update(bytes([is_server]))
    return digest.hexdigest()


def _flag(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized not in ("0", "1", "true", "false"):
        raise ValueError("Invalid telemetry flag")
    return normalized in ("1", "true")
