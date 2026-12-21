from core.contracts.query_report.peer_room_info import PeerRoomInfo


def gamespy_fields(room: PeerRoomInfo) -> dict:
    return room.model_dump(mode="json", by_alias=True, exclude={"game_name"})
