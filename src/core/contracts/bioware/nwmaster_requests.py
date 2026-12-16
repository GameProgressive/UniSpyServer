from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.nwmaster as nwmaster


class NWMasterRequest(gateway.Request):
    command: nwmaster.Command
    listener: Literal["NWMaster"] = "NWMaster"
