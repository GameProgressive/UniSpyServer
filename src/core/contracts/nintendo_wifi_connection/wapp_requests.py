from . import http as http


class WAPPRequest(http.Request):
    asset: bytes | None = None
    invalid_publication: bool = False
    asset_key: str = ""
    filters: dict[str, str] = {}
    asset_etag: str = ""
