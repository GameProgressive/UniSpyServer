"""Legacy ChatClub HTTP room directory, with encrypted private room passwords."""

import re

from sqlalchemy.orm import Session

from backends.services.chat.rooms import NotOwner, RoomDirectory, RoomLimit, TitleTaken
from core.contracts.gamespy.arcade_requests import ArcadeRequest

from . import data as storage
from .common import authenticated


def command(db: Session, request: ArcadeRequest) -> dict:
    p = request.params
    pid = authenticated(db, request)
    if pid is None:
        return dict(room="invalid_profile_credentials")
    cmd = p["cmd"].lower()
    channel = p.get("chan", "").strip()
    if cmd not in {"create", "modify", "destroy", "getpw", "getdesc"}:
        return dict(room="unknown_user_room_command")
    if cmd != "create" and not re.fullmatch(
        r"#gsp!cc_[^\\|\r\n ]{1,88}", channel, re.IGNORECASE
    ):
        return dict(room="invalid_user_room_channel")
    directory = RoomDirectory(storage.ChatClubStore(db, pid), limit=5)
    if cmd == "create" and not storage.select_pt_subscriptions_command(
        db, {"pid": pid}
    ):
        return dict(room="notsub")
    if cmd in {"destroy", "getdesc", "getpw"}:
        try:
            if cmd == "destroy":
                directory.destroy(channel)
                return dict(room="destroy")
            room = directory.get(channel)
            if cmd == "getdesc":
                return dict(room="description", title=room.title)
            secret = room.encrypted_password
            return dict(room="password", secret=secret)
        except NotOwner:
            return dict(room="notowner")
        except ValueError:
            return dict(room="internal_error")
    title = p.get("title", "").strip()
    if not title or len(title) > 512:
        return dict(room="nodesc")
    if p.get("room_error") == "invalid":
        return dict(room="invalid_user_room_password")
    if p.get("room_error"):
        return dict(room="private_rooms_unavailable")
    encrypted = request.room_token
    try:
        channel = directory.save(
            title, encrypted, channel=channel if cmd == "modify" else None
        )
    except RoomLimit:
        return dict(room="clublimit")
    except NotOwner:
        return dict(room="notowner")
    except TitleTaken:
        return dict(room="titleinuse")
    if cmd == "create":
        return dict(room="create", channel=channel, title=title)
    return dict(room="modify", channel=channel, title=title)
