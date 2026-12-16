from typing import Literal

import core.contracts.arcade as arcade
import core.contracts.gateway as gateway


class ArcadeRequest(gateway.Request):
    command: arcade.ArcadeFields
    listener: Literal["Arcade"] = "Arcade"
