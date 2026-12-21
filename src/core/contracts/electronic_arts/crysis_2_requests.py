from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.web_command as web_command


class Crysis2Request(gateway.FlatRequest, web_command.WebCommand):
    listener: Literal["Crysis2"] = "Crysis2"
    logical_file_id: str | None = None
    resource: str = ""
    alternative: str = ""
    flags: tuple[bool, bool, bool] | None = None
