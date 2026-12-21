from core.contracts.query_report.peer_room_info import PeerRoomInfo


def gamespy_fields(room: PeerRoomInfo) -> dict[str, str]:
    fields = room.model_dump(mode="json", by_alias=True, exclude={"game_name"})
    return {
        ("password" if k == "locked" else k): ("1" if v else "")
        if k == "locked"
        else str(v)
        for k, v in fields.items()
    }
