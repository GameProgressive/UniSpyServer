from frontends.gamespy.protocols.chat.aggregates.peer_room import PeerRoom


def channels(rooms):
    """Resolve catalog IDs locally before requesting occupancy."""
    result = {}
    for room in rooms:
        name = f"{PeerRoom.GroupRoomPrefix}{PeerRoom.TitleSeperator}{room.group_id}"
        result[room.group_id] = (name, name + PeerRoom.TitleSeperator)
    return result
