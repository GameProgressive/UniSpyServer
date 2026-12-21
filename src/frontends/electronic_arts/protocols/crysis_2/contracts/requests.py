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
        if data.method == "POST" and data.pairs is not None:
            fields = dict(data.pairs)
            try:
                data.logical_file_id = _identity(
                    fields, fields["isserver"].strip().lower() in ("1", "true")
                )
            except (KeyError, ValueError):
                data.logical_file_id = None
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
