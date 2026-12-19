from typing import Literal

import core.contracts.arcade as arcade
import core.contracts.gateway as gateway


class ArcadeRequest(gateway.FlatRequest, arcade.ArcadeFields):
    listener: Literal["Arcade"] = "Arcade"
