from pydantic import BaseModel, ConfigDict, Field


class Setting(BaseModel):
    key: str
    label: str
    value: str


class Row(BaseModel):
    name: str
    values: dict[str, str]


class Table(BaseModel):
    columns: list[str]
    rows: list[Row] = Field(max_length=256)


class Listing(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    map: str | None
    mode: str | None
    players: int | None
    maxPlayers: int | None
    country: str | None
    locked: bool
    settings: list[Setting]
    playerList: Table
    teamList: Table
