from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.tony_hawk as tonyhawk


class TonyHawkRequest(gateway.Request):
    command: tonyhawk.Command
    listener: Literal["TonyHawk"] = "TonyHawk"
