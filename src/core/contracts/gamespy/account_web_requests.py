from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.web_command as web_command


class AccountWebRequest(gateway.Request):
    command: web_command.WebCommand
    listener: Literal["AccountWeb"] = "AccountWeb"
