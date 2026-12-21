from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.web_command as web_command


class Crysis2Request(gateway.FlatRequest, web_command.WebCommand):
    listener: Literal["Crysis2"] = "Crysis2"
    operation: Literal["download", "upload"] = "download"
    metadata: dict[str, str] | None = None
    media_type: str | None = None
    logical_file_id: str | None = None
    allow_fallback: bool = False
    use_overrides: bool = False
    resource: str = ""
    alternative: str = ""
    flags: tuple[bool, bool, bool] | None = None
