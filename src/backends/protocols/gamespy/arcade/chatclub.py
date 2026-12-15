"""Legacy ChatClub HTTP room directory, with encrypted private room passwords."""

import os
import re

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import text
from sqlalchemy.orm import Session

from .common import Params, authenticated


def _valid(title: str) -> bool:
    parts = title.split("|")
    if (
        re.search(r"[\\\r\n]", title)
        or len(title) > 512
        or not parts[0].strip()
        or len(parts[0]) > 64
    ):
        return False
    return len(parts) == 1 or (
        len(parts) == 4
        and len(parts[1]) <= 255
        and re.fullmatch("[a-zA-Z0-9_]{0,16}", parts[2]) is not None
        and re.fullmatch("[a-fA-F0-9]{1,8}", parts[3]) is not None
    )


def _cipher() -> Fernet:
    return Fernet(os.getenv("UNISPY_ARCADE_ROOM_KEY", "").encode())


def command(db: Session, p: Params) -> str:
    pid = authenticated(db, p, chat=True)
    if pid is None:
        return "ERR_FAILURE\\Invalid profile credentials"
    cmd = p["cmd"].lower()
    channel = p.get("chan", "").strip()
    if cmd not in {"create", "modify", "destroy", "getpw", "getdesc"}:
        return "ERR_FAILURE\\Unknown User Room command"
    if cmd != "create" and not re.fullmatch(
        r"#gsp!cc_[^\\|\r\n ]{1,88}", channel, re.IGNORECASE
    ):
        return "ERR_FAILURE\\Invalid User Room channel"
    db.execute(text("SELECT pg_advisory_xact_lock(646513982107)"))
    if cmd == "create":
        if not db.scalar(
            text("""
            SELECT 1 FROM gamespy.pt_subscriptions s JOIN gamespy.profiles p ON p.user_id=s.user_id
            WHERE p.id=:pid AND (expires_at IS NULL OR expires_at>now())
              AND 'arcade.user_rooms.create'=ANY(capabilities)
        """),
            {"pid": pid},
        ):
            return "ERR_NOTSUB\\You must be a Game Tools or Founders' Club subscriber to create a User Room"
        if (
            db.execute(
                text(
                    "SELECT count(*) FROM gamespy.arcade_chatclubs WHERE profile_id=:pid"
                ),
                {"pid": pid},
            ).scalar_one()
            >= 5
        ):
            return "ERR_CLUBLIMIT\\You have reached the maximum limit of 5 userrooms"
    else:
        room = db.execute(
            text("""
            SELECT * FROM gamespy.arcade_chatclubs WHERE profile_id=:pid AND lower(channel)=lower(:channel) FOR UPDATE
        """),
            {"pid": pid, "channel": channel},
        ).first()
        if room is None:
            return "ERR_NOTOWNER\\You do not own that User Room"
        channel = room.channel
        if cmd == "destroy":
            db.execute(
                text("DELETE FROM gamespy.arcade_chatclubs WHERE id=:id"),
                {"id": room.id},
            )
            return "OK_DESTROY"
        if cmd == "getdesc":
            return "OK_GETDESC\\" + room.title
        if cmd == "getpw":
            try:
                password = (
                    _cipher().decrypt(bytes(room.private_password)).decode()
                    if room.private_password
                    else ""
                )
            except (ValueError, InvalidToken):
                return "ERR_FAILURE\\Internal error"
            return "OK_GETPW\\" + password
    title = p.get("title", "").strip()
    if not _valid(title):
        return "ERR_NODESC\\A User Room needs a title"
    if db.scalar(
        text("""
        SELECT 1 FROM gamespy.arcade_chatclubs WHERE channel<>:channel AND
        lower(split_part(title,'|',1))=lower(split_part(:title,'|',1))
    """),
        {"title": title, "channel": channel if cmd != "create" else ""},
    ):
        return "ERR_TITLEINUSE\\That User Room title is already in use"
    password = p.get("privpw", "").strip()
    if len(password) > 32 or re.search(r"[\\\r\n]", password):
        return "ERR_FAILURE\\Invalid User Room password"
    try:
        encrypted = _cipher().encrypt(password.encode()) if password else None
    except ValueError:
        return "ERR_FAILURE\\Private rooms unavailable"
    params = {"pid": pid, "channel": channel, "title": title, "secret": encrypted}
    if cmd == "create":
        channel = db.execute(
            text("""
            INSERT INTO gamespy.arcade_chatclubs(profile_id,title,private_password)
            VALUES (:pid,:title,:secret) RETURNING channel
        """),
            params,
        ).scalar_one()
        return f"OK_CREATE\\{channel}\\{title}"
    db.execute(
        text("""
        UPDATE gamespy.arcade_chatclubs SET title=:title,private_password=:secret
        WHERE profile_id=:pid AND channel=:channel
    """),
        params,
    )
    return f"OK_MODIFY\\{channel}\\{title}" + ("\\" + password if password else "")
