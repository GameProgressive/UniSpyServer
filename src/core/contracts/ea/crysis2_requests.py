from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.web_command as web_command


class Crysis2Request(gateway.Request):
    command: web_command.WebCommand
    listener: Literal["Crysis2"] = "Crysis2"
