import core.contracts.dwc.http as http


class NASRequest(http.Request):
    fields: dict[str, str] | None = None
