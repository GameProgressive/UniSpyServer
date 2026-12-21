from ..abstractions.contracts import ResponseBase
from . import results


class GameStats2Response(ResponseBase):
    _result: results.GameStats2Result

    def __init__(self, result: results.GameStats2Result) -> None:
        assert isinstance(result, results.GameStats2Result)
        super().__init__(result)

    def build(self) -> None:
        from .encoding import rankings

        if self._result.page is not None:
            self._result.body = rankings(*self._result.page)
        if self._result.export_rows is not None:
            self._result.body = export(self._result.export_rows)
        self.sending_buffer = self._result


def export(rows):
    from datetime import datetime, UTC
    import base64

    body = bytearray()
    for group, row in rows:
        instant = datetime.fromtimestamp(row.updated_at, UTC)
        # The legacy exporter places the region and UTC timestamp in one column.
        stamp = f"{instant:%a %b} {instant.day:2d} {instant:%H:%M:%S UTC %Y}"
        body.extend(f"{row.pid}\t{group}\t{row.region} {stamp}\t{row.score}\t".encode())
        body.extend(base64.urlsafe_b64encode(row.data) + b"\r\n")
    return bytes(body)
