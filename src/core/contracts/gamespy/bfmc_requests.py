from typing import Literal

from pydantic import JsonValue

import core.contracts.gateway as gateway


class ClanCommand(gateway.Message):
    action: str
    params: dict[str, JsonValue] | None


class BFMCRequest(gateway.FlatRequest, ClanCommand):
    listener: Literal["BFMC"] = "BFMC"
