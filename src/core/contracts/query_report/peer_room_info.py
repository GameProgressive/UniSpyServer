from pydantic import BaseModel


class PeerRoomInfo(BaseModel):
    game_name: str
    group_id: int
    room_name: str
    number_of_waiting: int = 0
    max_waiting: int = 200
    number_of_servers: int = 0
    number_of_players: int = 0
    max_players: int = 200
    locked: bool = False
    number_of_games: int = 0
    number_of_playing: int = 0
