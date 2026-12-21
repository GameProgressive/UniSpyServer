from typing import Literal

from pydantic import BaseModel, Field, JsonValue

import core.contracts.gateway as gateway


class RankingQuery(BaseModel):
    metric: Literal[
        "rank", "score", "points_per_hour", "vehicles", "kills", "kill_ratio"
    ]
    kit: int | None = Field(default=None, ge=1, le=5)
    vehicle: Literal["light", "medium", "heavy", "helicopter", "boat"] | None = None
    player_ids: list[int] = Field(default_factory=list, max_length=1024)


class ClanCommand(gateway.Message):
    action: str
    ranking: RankingQuery | None = None
    params: dict[str, JsonValue] | None


class BFMCRequest(gateway.FlatRequest, ClanCommand):
    listener: Literal["BFMC"] = "BFMC"
