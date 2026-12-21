from frontends.library.passwords import enroll, lookup, unlock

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
            action = fields.pop("action", "").strip().lower()
            if (
                raw.strip()
                and "\0" not in raw
                and "\ufffd" not in raw
                and action in ("acctcreate", "login", "svcloc")
            ):
                if action == "acctcreate":
                    fields["passwd"], self.fields["grant_envelope"] = enroll(
                        "nas", raw.encode()
                    )
                else:
                    fields["passwd"] = unlock("nas", raw.encode(), lookup(self))
        super()._data_operate()
