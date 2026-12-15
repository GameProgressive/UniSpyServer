from core.contracts.dwc.http import Request


class NASRequest(Request):
    fields: dict[str, str] | None = None
