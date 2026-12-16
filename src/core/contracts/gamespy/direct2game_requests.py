from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.web_command as web_command


class Direct2GameRequest(gateway.Request):
    command: web_command.WebCommand
    listener: Literal["Direct2Game"] = "Direct2Game"
