from ..abstractions.contracts import ResponseBase
from . import results


class GameStats2Response(ResponseBase):
    _result: results.GameStats2Result

    def __init__(self, result: results.GameStats2Result) -> None:
        assert isinstance(result, results.GameStats2Result)
        super().__init__(result)

    def build(self) -> None:
        from .encoding import rankings

        r = self._result
        r.headers = {
            "Content-Type": "text/plain; charset=utf-8"
            if r.export_rows is not None
            else "text/html",
            "Server": "GSTPRDSTATSWEB2",
            "X-Powered-By": "ASP.NET",
        }
        if r.outcome:
            r.body = {
                "invalid_profile": "invalid Gamestats2 profile ID",
                "configuration_unavailable": "Gamestats2 configuration unavailable",
                "invalid_challenge": "invalid Gamestats2 challenge",
                "storage_unavailable": "Gamestats2 storage unavailable",
                "missing_data": "missing Gamestats2 data",
                "invalid_data": "invalid Gamestats2 data",
                "profile_is_banned": "Gamestats2 profile is banned",
                "done": "done",
                "unknown_title": "unknown Gamestats2 title",
                "forbidden": "forbidden",
            }[r.outcome].encode()
        if self._result.page is not None:
            self._result.body = rankings(*self._result.page)
        if self._result.export_rows is not None:
            self._result.body = export(self._result.export_rows)
        self.sending_buffer = self._result


def export(rows):
    import base64
    from datetime import UTC, datetime

    body = bytearray()
    for group, row in rows:
        instant = datetime.fromtimestamp(row.updated_at, UTC)
        # The legacy exporter places the region and UTC timestamp in one column.
        stamp = f"{instant:%a %b} {instant.day:2d} {instant:%H:%M:%S UTC %Y}"
        body.extend(f"{row.pid}\t{group}\t{row.region} {stamp}\t{row.score}\t".encode())
        body.extend(base64.urlsafe_b64encode(row.data) + b"\r\n")
    return bytes(body)
