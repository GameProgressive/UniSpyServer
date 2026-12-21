from core.contracts.query_report.peer_room_info import PeerRoomInfo


_FIELDS = {
    "group_id": "groupid",
    "room_name": "hostname",
    "number_of_waiting": "numwaiting",
    "max_waiting": "maxwaiting",
    "number_of_servers": "numservers",
    "number_of_players": "numplayers",
    "max_players": "maxplayers",
    "number_of_games": "numgames",
    "number_of_playing": "numplaying",
    "locked": "password",
}


def gamespy_fields(room: PeerRoomInfo) -> dict[str, str]:
    fields = room.model_dump(mode="json", exclude={"game_name"})
    return {
        _FIELDS[k]: ("1" if v else "") if k == "locked" else str(v)
        for k, v in fields.items()
    }
