from . import http as http


class NASRequest(http.Request):
    fields: dict[str, str] | None = None
    salt_lookup: bool = False
