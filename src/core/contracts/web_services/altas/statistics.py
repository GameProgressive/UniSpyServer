"""Typed ATLAS statistics API shared by the HTTP frontend and FastAPI."""

from typing import Literal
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


class StatisticsRequest(RequestBase):
    new_session_id: str = ""
    new_connection_id: str = ""
    command_name: Action


class StatsQuery(BaseModel):
    gameid: int = Field(ge=0, le=2147483647)
    version: int = Field(ge=0, le=4294967295)
    queryid: UUID | None = None
    parameters: dict[str, str] = Field(default_factory=dict, max_length=16)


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
    status: int = 0
    category: str = "Overall"
    rows: list[Standing] = Field(default_factory=list)
