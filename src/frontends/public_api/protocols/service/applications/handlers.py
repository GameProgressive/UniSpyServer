import hashlib
from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class CatalogHandler(CmdHandlerBase):
    _request: requests.CatalogRequest
    _response: responses.CatalogResponse
    _result: results.CatalogResult

    def _response_construct(self):
        if self._result.event_state is not None:
            version = hashlib.sha256(self._result.event_state.encode()).hexdigest()[:24]
            last = self._request.headers.get("last-event-id", "")
            if not last:
                body = "event: ready\ndata: {}"
            elif last == version:
                body = ": heartbeat"
            else:
                body = 'event: change\ndata: {"topics":["games","gamespy","sc","mkw","runtime","website"]}'
            self._result.headers["ETag"] = f'"{version}"'
            self._result.body = f"retry: 5000\nid: {version}\n{body}\n\n".encode()
        super()._response_construct()
