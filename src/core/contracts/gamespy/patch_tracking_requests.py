from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.web_command as web_command


class PTRequest(gateway.FlatRequest, web_command.WebCommand):
    listener: Literal["PT"] = "PT"
