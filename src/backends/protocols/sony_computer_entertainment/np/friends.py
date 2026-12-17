"""Mutually accepted contacts and notifications for connected NP users."""

import struct

from sqlalchemy.orm import Session

from core.contracts.sony_computer_entertainment.np import MAX_PAYLOAD, Result, string
from core.contracts.sony_computer_entertainment.np_commands import Event
from core.contracts.sony_computer_entertainment.np_commands import Reply as Response

from . import data as storage


def presence(db: Session, uid: int, name: str, online: bool, out: Response) -> bytes:
    contacts = storage.select_np_relationships(db, {"uid": uid})
    groups: list[list[bytes]] = [[], [], [], []]
    for row in contacts:
        contact = string(row.npid)
        if row.outgoing:
            groups[3].append(contact)
        elif row.incoming:
            continue
        elif row.outgoing is not None and row.incoming is not None:
            groups[0].append(contact + bytes([bool(row.connection_id)]))
            if row.connection_id:
                out.events.append(
                    Event(
                        command=10,
                        name=name,
                        online=online,
                        connection_id=row.connection_id,
                    )
                )
        elif row.outgoing is not None:
            groups[1].append(contact)
        else:
            groups[2].append(contact)
    return b"".join(struct.pack("<I", len(g)) + b"".join(g) for g in groups)


def logout(db: Session, connection_id: str) -> Response:
    out = Response()
    user = storage.delete_np_sessions_logout(db, {"cid": connection_id}).first()
    if user:
        presence(db, user.user_id, user.npid, False, out)
    return out


def _fits(db: Session, uid: int, peer: int) -> bool:
    # Reserve space for each pending offer to become a full friendship.
    row = storage.select_np_accounts_fits(db, {"uid": uid, "peer": peer}).one()
    return row.used <= MAX_PAYLOAD and row.total <= 4096


def change(
    db: Session, uid: int, owner: str, cmd: int, name: str, out: Response
) -> bytes:
    owners = storage.select_np_accounts_change(db, {"uid": uid, "name": name}).all()
    if len(owners) != 2:
        return bytes(
            [
                Result.INVALID_INPUT
                if name.lower() == owner.lower()
                else Result.NOT_FOUND
            ]
        )
    target = next(row for row in owners if row.user_id != uid)
    pair = {"uid": uid, "peer": target.user_id}
    state = {
        row.sender: row.blocked
        for row in storage.select_np_relationships_change(db, pair)
    }
    if cmd == 7:
        storage.delete_np_relationships(db, pair)
        return b"\0"
    if cmd == 4 and any(state.values()):
        return bytes([Result.BLOCKED])
    if cmd == 4 and uid in state:
        return bytes([Result.ALREADY_FRIEND])
    if cmd in (4, 6) and not (
        _fits(db, uid, target.user_id) and _fits(db, target.user_id, uid)
    ):
        return bytes([Result.INVALID_INPUT])
    if cmd in (5, 6):
        deleted = storage.delete_np_relationships_change(db, pair).first()
        if cmd == 6:
            storage.insert_np_relationships_change(db, pair)
        if not deleted:
            return bytes([Result.OK if cmd == 6 else Result.NOT_FOUND])
        event = 9
    else:
        storage.insert_np_relationships(db, pair)
        event = 8 if target.user_id in state else 7
    if event != 7:
        out.events.append(
            Event(command=event, name=target.npid, online=bool(target.connection_id))
        )
    if target.connection_id:
        out.events.append(
            Event(
                command=event,
                name=owner,
                online=True,
                connection_id=target.connection_id,
            )
        )
    return b"\0"
