import core.contracts.web_command as web_command

from . import http as http


class DLS1Request(http.FlatRequest, web_command.WebCommand):
    asset_size: int | None = None
    asset: bytes | None = None
    invalid_publication: bool = False
    asset_key: str = ""
    download_action: str = ""
    game_code: str = ""
    grant: str = ""
    page_size: int | None = None
    start: int = 0
    attributes: tuple[str, str, str] = ("", "", "")
    filename: str = ""
    candidate_index: int | None = None
    selection_token: str = ""
    envelope_lookup: bool = False
