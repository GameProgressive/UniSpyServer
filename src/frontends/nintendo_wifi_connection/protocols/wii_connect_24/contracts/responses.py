from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class WiiConnect24Response(ResponseBase):
    _result: results.WiiConnect24Result

    def __init__(self, result: results.WiiConnect24Result) -> None:
        assert isinstance(result, results.WiiConnect24Result)
        super().__init__(result)

    def build(self) -> None:
        r = self._result
        if r.interval:
            for span in ("mail-download", "mail-check", "download"):
                r.headers[f"x-wii-{span}-span"] = r.interval
        if r.mail_outcome or r.mail_check is not None:
            r.headers.update(
                {"content-type": "text/plain;charset=utf-8", "server": "WiiConnect24"}
            )
        if r.asset_modified is not None:
            from email.utils import formatdate

            modified = formatdate(r.asset_modified, usegmt=True)
            r.headers = {
                "etag": r.asset_tag,
                "last-modified": modified,
                "server": "WiiConnect24",
                "content-type": r.asset_type,
            }
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
