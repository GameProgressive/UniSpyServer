import core.contracts.web_command as web_command

from . import http as http


class DLS1Request(http.FlatRequest, web_command.WebCommand):
    asset: bytes | None = None
    invalid_publication: bool = False
    asset_key: str = ""
    filters: dict[str, str] = {}
    envelope_lookup: bool = False
