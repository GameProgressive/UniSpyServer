from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class DLS1Handler(CmdHandlerBase):
    _request: requests.DLS1Request
    _response: responses.DLS1Response
    _result: results.DLS1Result

    def _data_operate(self):
        from frontends.library.passwords import lookup, unlock

        if self._request.path == "/download" and self._request.method == "POST":
            fields = {key: value.strip() for key, value in self.fields.pop("pairs", [])}
            from ..contracts.requests import _valid_filename

            if fields["action"].lower() == "contents" and not _valid_filename(
                fields.get("contents", "")
            ):
                fields.pop("contents", None)
            raw = fields.pop("passwd", "")
            self.fields.update(
                game_code=fields["gamecd"].upper(),
                download_action=fields["action"].lower(),
                attributes=tuple(
                    fields.get(key, "") for key in ("attr1", "attr2", "attr3")
                ),
                filename=fields.get("contents", ""),
                selection_token=fields.get("token", ""),
                page_size=_page(fields.get("num", ""), None),
                start=_page(fields.get("offset", ""), 0),
            )
            if raw:
                self.fields["grant"] = unlock("dls1", raw.encode(), lookup(self))
        super()._data_operate()
        if self._request.path == "/download" and self._request.method == "POST":
            from .download import format_download

            count = self._result.candidate_count
            if count is not None:
                if count:
                    from secrets import randbelow

                    day = self._result.login_day
                    self.fields["candidate_index"] = (
                        randbelow(count) if day is None else day % count
                    )
                    super()._data_operate()
                else:
                    self._result.rows = []
            format_download(self._result, self._request, fields)


def _page(value: str, default: int | None) -> int | None:
    value = value.removeprefix("+")
    if value.isascii() and value.isdecimal() and len(value) <= 20:
        return min(int(value), 2**63 - 1)
    return default
