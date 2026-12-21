from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class WAPPResponse(ResponseBase):
    _result: results.WAPPResult

    def __init__(self, result: results.WAPPResult) -> None:
        assert isinstance(result, results.WAPPResult)
        super().__init__(result)

    def build(self) -> None:
        r = self._result
        if r.asset_modified is not None:
            from email.utils import formatdate

            modified = formatdate(r.asset_modified, usegmt=True)
            r.headers = {
                "ETag": r.asset_tag,
                "Last-Modified": modified,
                "Server": "WiiApp",
                "Content-Type": r.asset_type,
                "Content-Length": str(r.asset_size),
            }
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
