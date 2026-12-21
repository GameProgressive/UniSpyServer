from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class DLS1Handler(CmdHandlerBase):
    _request: requests.DLS1Request
    _response: responses.DLS1Response
    _result: results.DLS1Result

    def _data_operate(self):
        from frontends.library.passwords import lookup, unlock

        if self._request.path == "/download" and self.fields.get("pairs"):
            pairs = self.fields["pairs"]
            raw = dict(pairs).get("passwd", "").strip()
            self.fields["pairs"] = [p for p in pairs if p[0] != "passwd"]
            if raw:
                grant = unlock("dls1", raw.encode(), lookup(self))
                self.fields["pairs"].append(["passwd", grant])
        super()._data_operate()
