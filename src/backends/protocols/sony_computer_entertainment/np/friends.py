"""Mutually accepted contacts and notifications for connected NP users."""

from sqlalchemy.orm import Session

from core.contracts.sony_computer_entertainment.np import Result
from core.contracts.sony_computer_entertainment.np_commands import Event, Reply

from . import data as storage


def presence(
    db: Session, uid: int, name: str, online: bool, out: Reply
) -> list[list[tuple[str, bool]]]:
    contacts = storage.select_np_relationships(db, {"uid": uid})
    groups: list[list[tuple[str, bool]]] = [[], [], [], []]
    for row in contacts:
        contact = (row.npid, False)
        if row.outgoing:
            groups[3].append(contact)
        elif row.incoming:
            continue
        elif row.outgoing is not None and row.incoming is not None:
            groups[0].append((row.npid, bool(row.connection_id)))
            if row.connection_id:
                out.events.append(
                    Event(
                        command="presence",
                        name=name,
                        online=online,
                        connection_id=row.connection_id,
                    )
                )
        elif row.outgoing is not None:
            groups[1].append(contact)
        else:
            groups[2].append(contact)
    return groups


def logout(db: Session, connection_id: str) -> Reply:
    out = Reply()
    user = storage.delete_np_sessions_logout(db, {"cid": connection_id}).first()
    if user:
        presence(db, user.user_id, user.npid, False, out)
    return out


def _fits(db: Session, uid: int, peer: int) -> bool:
    # Reserve space for each pending offer to become a full friendship.
    row = storage.select_np_accounts_fits(db, {"uid": uid, "peer": peer}).one()
    return row.used <= row.budget and row.total <= 4096


def change(
    db: Session, uid: int, owner: str, cmd: str, name: str, out: Reply
) -> Result:
    owners = storage.select_np_accounts_change(db, {"uid": uid, "name": name}).all()
    if len(owners) != 2:
        return (
            Result.INVALID_INPUT if name.lower() == owner.lower() else Result.NOT_FOUND
        )
    target = next(row for row in owners if row.user_id != uid)
    pair = {"uid": uid, "peer": target.user_id}
    state = {
        row.sender: row.blocked
        for row in storage.select_np_relationships_change(db, pair)
    }
    if cmd == "UnblockUser":
        storage.delete_np_relationships(db, pair)
        return Result.OK
    if cmd == "AddFriend" and any(state.values()):
        return Result.BLOCKED
    if cmd == "AddFriend" and uid in state:
        return Result.ALREADY_FRIEND
    if cmd in ("AddFriend", "BlockUser") and not (
        _fits(db, uid, target.user_id) and _fits(db, target.user_id, uid)
    ):
        return Result.INVALID_INPUT
    if cmd in ("RemoveFriend", "BlockUser"):
        deleted = storage.delete_np_relationships_change(db, pair).first()
        if cmd == "BlockUser":
            storage.insert_np_relationships_change(db, pair)
        if not deleted:
            return Result.OK if cmd == "BlockUser" else Result.NOT_FOUND
        event = "removed"
    else:
        storage.insert_np_relationships(db, pair)
        event = "accepted" if target.user_id in state else "requested"
    if event != "requested":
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
    return Result.OK
