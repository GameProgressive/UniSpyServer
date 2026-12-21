"""Typed ATLAS statistics API shared by the HTTP frontend and FastAPI."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

import core.contracts.base as core

from ..base import RequestBase

type Scope = Literal["Game", "Player", "Team"]
type Action = Literal["GetGameStats", "GetPlayerStats", "GetTeamStats"]
SCOPES: dict[Action, Scope] = {
    "GetGameStats": "Game",
    "GetPlayerStats": "Player",
    "GetTeamStats": "Team",
}


class StatsQuery(BaseModel):
    gameid: int = Field(ge=0, le=2147483647)
    version: int = Field(ge=0, le=4294967295)
    queryid: UUID | None = None
    owner_ids: list[Annotated[int, Field(ge=0, le=4294967295)]] | None = Field(
        default=None, max_length=1000
    )
    offset: int = Field(ge=0, le=4294967295000)
    limit: int = Field(ge=1, le=1000)


class StatisticsRequest(RequestBase):
    command_name: Action
    query: StatsQuery | None = None
    unknown_query: bool = False
    identity: tuple[int, int] | None = None
    certificate_present: bool = False


class Standing(BaseModel):
    owner_id: int
    rank: int
    played: int
    wins: int
    losses: int
    draws: int
    disconnects: int
    desyncs: int
    rating: int


class StatisticsResult(core.ResultBase):
    action: Action
    outcome: str = "ok"
    category: str = "Overall"
    rows: list[Standing] = Field(default_factory=list)
