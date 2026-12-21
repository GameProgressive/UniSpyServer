from frontends.library.passwords import derive, lookup
from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class NASHandler(CmdHandlerBase):
    _request: requests.NASRequest
    _response: responses.NASResponse
    _result: results.NASResult

    def _data_operate(self):
        fields = self.fields.get("fields")
        if fields:
            raw = fields.pop("passwd", "")
            action = fields.get("action", "").strip().lower()
            if (
                raw.strip()
                and "\0" not in raw
                and "\ufffd" not in raw
                and action in ("acctcreate", "login", "svcloc")
            ):
                salt = lookup(self) if action != "acctcreate" else ""
                fields["passwd"] = derive(raw.encode(), salt).hex()
        super()._data_operate()
