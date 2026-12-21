from . import http as http


class WAPPRequest(http.Request):
    asset_etag: str = ""
