from pydantic import BaseModel, ConfigDict, Field


class PeerRoomInfo(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    game_name: str
    group_id: int = Field(alias="groupid")
    room_name: str = Field(alias="hostname")
    number_of_waiting: int = Field(default=0, alias="numwaiting")
    max_waiting: int = Field(default=200, alias="maxwaiting")
    number_of_servers: int = Field(default=0, alias="numservers")
    number_of_players: int = Field(default=0, alias="numplayers")
    max_players: int = Field(default=200, alias="maxplayers")
    locked: bool = False
    number_of_games: int = Field(default=0, alias="numgames")
    number_of_playing: int = Field(default=0, alias="numplaying")
